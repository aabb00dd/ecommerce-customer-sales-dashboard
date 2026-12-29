"""Replay historical order snapshots to Kafka and land them through Spark."""

import argparse
import csv
import json
import os
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
import pyspark
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    BooleanType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

from .cli import ROOT

EVENT_SCHEMA = StructType(
    [
        StructField("schema_version", IntegerType()),
        StructField("simulated", BooleanType()),
        StructField("event_id", StringType()),
        StructField("order_id", StringType()),
        StructField("occurred_at", StringType()),
        StructField("order_status", StringType()),
    ]
)
STATUSES = {
    "approved",
    "canceled",
    "created",
    "delivered",
    "invoiced",
    "processing",
    "shipped",
    "unavailable",
}


def historical_event(row: dict) -> dict:
    occurred = datetime.fromisoformat(row["order_purchase_timestamp"]).replace(
        tzinfo=UTC
    )
    return {
        "schema_version": 1,
        "simulated": True,
        "event_id": f"olist-order:{row['order_id']}",
        "order_id": row["order_id"],
        "occurred_at": occurred.isoformat(),
        "order_status": row["order_status"].lower(),
    }


def validate_event(event: dict | None) -> tuple | None:
    if (
        not event
        or event.get("schema_version") != 1
        or event.get("simulated") is not True
        or not event.get("order_id")
        or len(event["order_id"]) > 64
        or event.get("event_id") != f"olist-order:{event['order_id']}"
        or event.get("order_status") not in STATUSES
    ):
        return None
    try:
        occurred = datetime.fromisoformat(event.get("occurred_at") or "")
        if occurred.tzinfo is None:
            return None
        occurred = occurred.astimezone(UTC)
    except (ValueError, OverflowError):
        return None
    if not (
        datetime(2016, 1, 1, tzinfo=UTC) <= occurred < datetime(2019, 1, 1, tzinfo=UTC)
    ):
        return None
    return event["event_id"], event["order_id"], occurred, event["order_status"]


def publish_records(broker: str, topic: str, records) -> int:
    from confluent_kafka import Producer

    producer = Producer(
        {
            "bootstrap.servers": broker,
            "enable.idempotence": True,
            "delivery.timeout.ms": 30000,
        }
    )
    deliveries_failed = []

    def delivered(error, _):
        if error is not None:
            deliveries_failed.append(str(error))

    count = 0
    for key, value in records:
        while True:
            try:
                producer.produce(
                    topic, key=key, value=json.dumps(value), on_delivery=delivered
                )
                break
            except BufferError:
                producer.poll(0.5)
        producer.poll(0)
        count += 1
    undelivered = producer.flush(35)
    if undelivered or deliveries_failed:
        raise RuntimeError(
            f"Kafka did not acknowledge all {count} messages: {deliveries_failed[:1]}"
        )
    return count


def publish_snapshot(broker: str, topic: str, source: Path, limit: int | None) -> int:
    with source.open(encoding="utf-8-sig", newline="") as stream:
        events = [historical_event(row) for row in csv.DictReader(stream)]
    events.sort(key=lambda event: (event["occurred_at"], event["event_id"]))
    return publish_records(
        broker, topic, ((event["order_id"], event) for event in events[:limit])
    )


def initialize(connection: psycopg.Connection) -> None:
    connection.execute((ROOT / "infra" / "streaming.sql").read_text())


def land(connection: psycopg.Connection, topic: str, rows, late_days: int) -> Counter:
    counts = Counter()
    with connection.transaction():
        connection.execute(
            "insert into olist_stream.progress(topic) values (%s) on conflict do nothing",
            (topic,),
        )
        previous = connection.execute(
            "select max_event_time from olist_stream.progress where topic = %s for update",
            (topic,),
        ).fetchone()[0]
        if previous is not None:
            previous = previous.astimezone(UTC)
        cutoff = previous - timedelta(days=late_days) if previous is not None else None
        frontier = previous
        for row in rows:
            coordinate = (topic, row.partition_id, row.kafka_offset)
            inserted = connection.execute(
                """
                insert into olist_stream.bronze_message
                    (topic, partition_id, kafka_offset, payload, disposition)
                values (%s,%s,%s,%s,'received') on conflict do nothing
                returning kafka_offset
            """,
                (*coordinate, row.payload),
            ).fetchone()
            if inserted is None:
                counts["offset_retry"] += 1
                continue
            event = validate_event(row.event.asDict() if row.event else None)
            state = "invalid_event"
            if event is not None:
                previous_event = connection.execute(
                    """
                    select (order_id, occurred_at, order_status) = (%s, %s, %s)
                    from olist_stream.silver_order_event
                    where topic = %s and event_id = %s
                """,
                    (*event[1:], topic, event[0]),
                ).fetchone()
                if previous_event is not None:
                    state = "duplicate" if previous_event[0] else "conflicting_replay"
                elif cutoff is not None and event[2] < cutoff:
                    state = "too_late"
                else:
                    connection.execute(
                        """
                        insert into olist_stream.silver_order_event
                            (topic,event_id,order_id,occurred_at,order_status,partition_id,kafka_offset)
                        values (%s,%s,%s,%s,%s,%s,%s)
                    """,
                        (topic, *event, *coordinate[1:]),
                    )
                    frontier = (
                        max(frontier, event[2]) if frontier is not None else event[2]
                    )
                    state = "accepted"
            connection.execute(
                """
                update olist_stream.bronze_message set disposition = %s
                where (topic, partition_id, kafka_offset) = (%s,%s,%s)
            """,
                (state, *coordinate),
            )
            if state not in {"accepted", "duplicate"}:
                connection.execute(
                    """
                    insert into olist_stream.dead_letter(topic,partition_id,kafka_offset,reason)
                    values (%s,%s,%s,%s)
                """,
                    (*coordinate, state),
                )
            counts[state] += 1
        connection.execute(
            "update olist_stream.progress set max_event_time = %s where topic = %s",
            (frontier, topic),
        )
    return counts


def flush_dead_letters(
    connection: psycopg.Connection, broker: str, topic: str, dlq: str
) -> None:
    while True:
        with connection.transaction():
            pending = connection.execute(
                """
                select partition_id, kafka_offset, reason from olist_stream.dead_letter
                where topic = %s and sent_at is null
                order by partition_id, kafka_offset limit 500 for update
            """,
                (topic,),
            ).fetchall()
            if not pending:
                return
            publish_records(
                broker,
                dlq,
                (
                    (
                        f"{topic}:{partition}:{offset}",
                        {
                            "source_topic": topic,
                            "partition": partition,
                            "offset": offset,
                            "reason": reason,
                        },
                    )
                    for partition, offset, reason in pending
                ),
            )
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    update olist_stream.dead_letter set sent_at = now()
                    where (topic, partition_id, kafka_offset) = (%s,%s,%s)
                """,
                    [(topic, p, o) for p, o, _ in pending],
                )


def consume(args) -> None:
    with psycopg.connect(autocommit=True) as db:
        with db.transaction():
            # Serialize object creation across initialization, including different topics.
            db.execute("select pg_advisory_xact_lock(275928146)")
            initialize(db)
        flush_dead_letters(db, args.broker, args.topic, args.dead_letter_topic)
    builder = (
        SparkSession.builder.appName("olist-kafka-replay")
        .master(os.getenv("SPARK_MASTER", "local[2]"))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
    )
    if jars := os.getenv("OLIST_KAFKA_JARS"):
        builder = builder.config("spark.jars", jars)
    else:
        builder = builder.config(
            "spark.jars.packages",
            f"org.apache.spark:spark-sql-kafka-0-10_2.13:{pyspark.__version__}",
        )
    spark = builder.getOrCreate()

    def sink(batch, batch_id):
        rows = batch.orderBy("partition_id", "kafka_offset").toLocalIterator()
        with psycopg.connect(autocommit=True) as db:
            counts = land(db, args.topic, rows, args.late_days)
            flush_dead_letters(db, args.broker, args.topic, args.dead_letter_topic)
        print(
            json.dumps({"stream_batch": batch_id, "dispositions": counts}), flush=True
        )

    try:
        source = (
            spark.readStream.format("kafka")
            .option("kafka.bootstrap.servers", args.broker)
            .option("subscribe", args.topic)
            .option("startingOffsets", "earliest")
            .option("failOnDataLoss", "true")
            .option("maxOffsetsPerTrigger", args.max_offsets)
            .load()
        )
        query = (
            source.select(
                F.col("partition").alias("partition_id"),
                F.col("offset").alias("kafka_offset"),
                F.col("value").alias("payload"),
                F.from_json(F.col("value").cast("string"), EVENT_SCHEMA).alias("event"),
            )
            .writeStream.foreachBatch(sink)
            .option("checkpointLocation", str(args.checkpoint))
        )
        if args.available_now:
            query = query.trigger(availableNow=True)
        query.start().awaitTermination()
    finally:
        spark.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--broker", default=os.environ.get("OLIST_KAFKA_BROKER", "localhost:19092")
    )
    parser.add_argument("--topic", default="olist.orders.v1")
    commands = parser.add_subparsers(dest="action", required=True)
    producer = commands.add_parser("produce")
    producer.add_argument(
        "--orders", type=Path, default=Path("data/raw/olist_orders_dataset.csv")
    )
    producer.add_argument("--limit", type=int)
    consumer = commands.add_parser("consume")
    consumer.add_argument(
        "--checkpoint", type=Path, default=Path("data/lake/stream-checkpoint")
    )
    consumer.add_argument("--dead-letter-topic", default="olist.orders.dlq.v1")
    consumer.add_argument("--late-days", type=int, default=7)
    consumer.add_argument("--max-offsets", type=int, default=2000)
    consumer.add_argument("--available-now", action="store_true")
    args = parser.parse_args()
    if args.action == "produce":
        if args.limit is not None and args.limit < 1:
            parser.error("--limit must be positive")
        print(
            json.dumps(
                {
                    "acknowledged": publish_snapshot(
                        args.broker, args.topic, args.orders, args.limit
                    )
                }
            )
        )
    else:
        if (
            args.topic == args.dead_letter_topic
            or args.late_days < 0
            or not 1 <= args.max_offsets <= 5000
        ):
            parser.error(
                "Use a separate dead-letter topic, a nonnegative lateness and 1–5000 offsets"
            )
        consume(args)


if __name__ == "__main__":
    main()
