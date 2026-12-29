# Historical order replay through Kafka

The streaming profile simulates one immutable event per order from the original CSV. It publishes the status observed in the supplied snapshot. Purchase timestamps are treated as UTC for this simulation. Olist provides neither a live feed nor a complete status-change history.

```mermaid
flowchart LR
    CSV["Historical orders CSV"] --> Producer["Python replay producer"]
    Producer --> Kafka["Kafka in KRaft mode"]
    Kafka --> Spark["Spark Structured Streaming"]
    Spark --> Bronze["PostgreSQL Bronze / raw Kafka payload and offset"]
    Bronze --> Silver["Silver / deduplicated order events"]
    Silver --> Gold["Gold / simulated order counts by day and status"]
    Bronze --> Outbox["Durable rejection outbox"]
    Outbox --> DLQ["Kafka dead-letter topic"]
    Spark --> CP["Spark offset checkpoint"]
```

## Run locally

Prepare `.env` and the input files using the [local setup](../README.md#run-locally). The Kafka listener and controller stay inside the local Compose network. Start the existing PostgreSQL service and the optional broker, then initialize the topics.

```sh
docker compose --profile streaming up -d --wait postgres kafka
for topic in olist.orders.v1 olist.orders.dlq.v1; do
  docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
    --bootstrap-server kafka:29092 --create --if-not-exists \
    --topic "$topic" --partitions 1 --replication-factor 1
done
docker compose --profile streaming build streaming
docker compose --profile streaming run --rm streaming python -m olist_pipeline.streaming produce
docker compose --profile streaming run --rm streaming python -m olist_pipeline.streaming consume --available-now
```

Use `produce --limit 1000` for a smaller simulation. Drop `--available-now` to poll continuously. Spark resolves the Kafka connector matching its locked PySpark version from Maven Central. Use `OLIST_KAFKA_JARS` with pre-resolved, compatible JARs when the environment cannot access Maven. Specify a separate checkpoint path for each topic or simulation. Keep the checkpoint under `data/lake/` when you want it to survive container starts.

```sql
select disposition, count(*) from olist_stream.bronze_message group by 1;
select * from olist_stream.gold_daily_activity order by order_day, order_status;
select reason, count(*) from olist_stream.dead_letter group by 1;
```

## Delivery and quality contract

- Bronze stores the original Kafka bytes and one row per topic, partition and offset. A Kafka retry of the same coordinate leaves the transaction unchanged.
- The versioned JSON event contains the source order ID, a deterministic event ID, a purchase timestamp, the observed order status and a simulation flag. Silver admits one valid original event per order per topic. Replaying a historical CSV creates additional Bronze deliveries and keeps one Silver order event. A changed payload for a previously accepted key is a conflict.
- Each microbatch uses the last committed maximum event time minus seven days by default. Unseen events before that cutoff go to the dead-letter outbox. Out-of-order events within the window are accepted. Previously accepted IDs remain deduplicated after the cutoff advances.
- Spark commits offsets after the PostgreSQL transaction and dead-letter publishing return. The durable outbox retries unacknowledged sends and uses one deterministic Kafka key per rejected source coordinate. A crash between Kafka acknowledgement and recording it can repeat a dead-letter notification. The notification includes a reason and source coordinates. Payload bytes stay in restricted Bronze.
- This is a bounded, single-worker simulation. The driver transfers at most 5,000 Kafka records per microbatch. Topic recreation restarts Kafka offsets, so use a new topic, a new checkpoint and a clean simulation namespace for a new broker generation. Stop with `docker compose --profile streaming stop kafka` to preserve the broker data. The existing Kafka volume contains offsets for the current generation.
- The stream uses a parallel medallion path in `olist_stream`. Its `order_id` is the canonical Olist key. The simulation publishes activity counts and leaves the batch `gold` tables, metrics and Power BI source intact.

The streaming integration test uses Kafka, PostgreSQL and Spark to check restart from a checkpoint, duplicates, conflicting payloads, accepted and rejected late arrivals, invalid payloads, and re-reading offsets. Use the existing test-only Compose database or a disposable local database.

```sh
docker compose --profile streaming run --rm -e OLIST_STREAMING_INTEGRATION=1 \
  streaming pytest -m streaming -q
```
