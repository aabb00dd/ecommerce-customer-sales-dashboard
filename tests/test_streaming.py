import argparse
import os
import uuid
from datetime import datetime

import pytest

from olist_pipeline import streaming


def sample(key, date="2018-06-30"):
    return streaming.historical_event(
        {"order_id": key, "order_purchase_timestamp": date, "order_status": "delivered"}
    )


def test_order_contract():
    event = sample("fixture")
    assert streaming.validate_event(event)[:2] == ("olist-order:fixture", "fixture")
    assert streaming.validate_event({**event, "simulated": False}) is None
    assert streaming.validate_event({**event, "event_id": "unrelated"}) is None
    assert streaming.validate_event({**event, "occurred_at": "2018-06-30"}) is None


@pytest.mark.streaming
@pytest.mark.skipif(
    os.getenv("OLIST_STREAMING_INTEGRATION") != "1",
    reason="requires Kafka, PostgreSQL and Java",
)
def test_kafka_replay_and_dead_letters(tmp_path, database, monkeypatch):
    from confluent_kafka import Consumer
    from confluent_kafka.admin import AdminClient, NewTopic

    broker = os.getenv("OLIST_KAFKA_BROKER", "localhost:19092")
    # This warehouse session sees the local hour repeated when DST ends.
    monkeypatch.setenv("PGTZ", "Europe/Stockholm")
    topic = f"olist-test-{uuid.uuid4().hex[:8]}"
    dlq = f"{topic}.dlq"
    admin = AdminClient({"bootstrap.servers": broker})
    for future in admin.create_topics(
        [NewTopic(name, 1, 1) for name in (topic, dlq)]
    ).values():
        future.result(20)
    try:
        args = argparse.Namespace(
            broker=broker,
            topic=topic,
            dead_letter_topic=dlq,
            checkpoint=tmp_path / "checkpoint",
            late_days=7,
            max_offsets=50,
            available_now=True,
        )
        accepted = sample("first", "2018-10-28T00:30:00")
        streaming.publish_records(broker, topic, [("first", accepted)])
        streaming.consume(args)

        streaming.publish_records(
            broker,
            topic,
            [
                ("first", accepted),
                ("first", {**accepted, "order_status": "shipped"}),
                ("recent", sample("recent", "2018-10-25")),
                ("late", sample("late", "2018-10-10")),
                ("bad", {"schema_version": 2}),
            ],
        )
        streaming.consume(args)

        stats = database.execute("""
            select disposition, count(*) from olist_stream.bronze_message
            group by disposition
        """).fetchall()
        assert dict(stats) == {
            "accepted": 2,
            "duplicate": 1,
            "conflicting_replay": 1,
            "too_late": 1,
            "invalid_event": 1,
        }
        assert (
            database.execute("""
            select sum(simulated_orders) from olist_stream.gold_daily_activity
        """).fetchone()[0]
            == 2
        )
        assert (
            database.execute("""
            select to_regclass('gold.fact_orders')
        """).fetchone()[0]
            is None
        )
        assert (
            database.execute("""
            select count(*) from olist_stream.dead_letter where sent_at is not null
        """).fetchone()[0]
            == 3
        )
        assert (
            database.execute("select max_event_time from olist_stream.progress")
            .fetchone()[0]
            .timestamp()
            == datetime.fromisoformat("2018-10-28T00:30:00+00:00").timestamp()
        )

        # Re-read from earliest offsets with a fresh Spark checkpoint.
        args.checkpoint = tmp_path / "recreated-checkpoint"
        streaming.consume(args)
        assert (
            database.execute(
                "select count(*) from olist_stream.bronze_message"
            ).fetchone()[0]
            == 6
        )

        consumer = Consumer(
            {
                "bootstrap.servers": broker,
                "group.id": topic,
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,
            }
        )
        try:
            consumer.subscribe([dlq])
            messages = consumer.consume(3, timeout=15)
            assert all(message.error() is None for message in messages)
            assert {message.key().decode() for message in messages} == {
                f"{topic}:0:{i}" for i in (2, 4, 5)
            }
        finally:
            consumer.close()
    finally:
        for future in admin.delete_topics([topic, dlq]).values():
            future.result(20)
