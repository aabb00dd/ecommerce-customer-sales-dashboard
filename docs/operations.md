# Local operations

The default PostgreSQL instance and Airflow UI bind to loopback. Keep the chosen local password in ignored `.env`. Compose uses PostgreSQL's native initialization, and the pipeline creates its operational and Silver schemas on first run. SQL and dbt need an owner connection for DDL and publication. Use a separate reporting role for Power BI.

## Daily historical replay

Use an empty inbox. Keep your full snapshot and replay in separate PostgreSQL instances to compare results over time. Do not mix the later full snapshot with earlier planned batches in one historical time series.

```sh
docker compose run --rm pipeline python -m olist_pipeline.cli prepare-replay \
  --bootstrap-through 2018-08-25 --daily-through 2018-08-29

docker compose run --rm pipeline python -m olist_pipeline.cli run-inbox --limit 5
```

The first folder has all nine source headers and data through the bootstrap date. Subsequent folders contain arrivals on individual days. Empty days have no folder. The ready marker is written before the entire replay inbox is atomically installed. For manually supplied daily arrivals, copy files to a temporary directory, add `_READY`, then move the directory into `data/inbox/YYYY-MM-DD` on the same filesystem.

Airflow discovers ready arrivals every day at 06:00 UTC. It works through up to seven folders per invocation, retries failed tasks twice with backoff, and also supports manual DAG triggers.

```sh
docker compose --profile orchestration up -d --build airflow
docker compose logs airflow
```

Open the Airflow UI at [localhost:8790](http://localhost:8790) and trigger `olist_daily` to test the first batch. Use the local standalone credentials reported by Airflow. Standalone Airflow metadata lives in a separate volume. Use a managed Airflow environment and a supported metadata database for shared scheduling.

## Retry or backfill

```sh
docker compose run --rm pipeline python -m olist_pipeline.cli run \
  --batch 2018-08-28 --input data/inbox/2018-08-28

docker compose run --rm pipeline python -m olist_pipeline.cli run \
  --batch 2018-01-03 --input data/inbox/2018-01-03 --backfill
```

Use the original immutable input on a retry. The scheduler pauses new publication while a batch has a committed Silver checkpoint without a published Gold checkpoint. Inspect the failed step and rerun that batch first. The same date and fingerprint skip a completed batch. To correct a source file that was already landed, submit corrected rows in a new logical batch. A stale historical backfill cannot overwrite a key from a newer logical batch. Current Power BI imports should refresh after a published batch finishes.

```sql
select batch_date, stage, published_at, quality
from pipeline_ops.batch order by batch_date desc;

select started_at, batch_date, status, step, error_type
from pipeline_ops.attempt order by started_at desc;

select batch_date, source_table, source_row, severity, codes
from pipeline_ops.record_issue
where source_table = 'orders';

select * from gold.dq_relationships;
select * from gold.kpi_reconciliation;
```

Use a Bronze file from the reported batch and table to inspect `_source_row`. Optional `OLIST_ALERT_WEBHOOK` receives JSON event details. Keep its value out of Git and logs.

## Read-only reporting role

In PostgreSQL, as the owner, create a login without elevated permissions and set its password using `\password olist_reader` in psql.

```sql
create role olist_reader login;
grant usage on schema gold to olist_reader;
grant select on all tables in schema gold to olist_reader;
```

Grant access after the first publish, then set `OLIST_GOLD_READER=olist_reader` in `.env` so each Gold release refreshes its grants. Store reports and downstream imports outside the swapped schema. Direct PostgreSQL views depending on the old Gold relations will cause the next publication transaction to fail at the dependency check.

## dbt catalog and local tests

```sh
docker compose run --rm -e OLIST_DBT_SCHEMA=gold pipeline \
  sh -c 'DBT_ENV_SECRET_PG_PASSWORD="$PGPASSWORD" dbt docs generate --project-dir analytics --profiles-dir analytics'
docker compose run --rm -e OLIST_INTEGRATION=1 pipeline pytest -q
```

The catalog HTML, manifest and catalog JSON are written under `data/.dbt/target`. PostgreSQL fixtures create and drop a disposable test database, so use a local role with `CREATEDB`. Use `uv run --locked pytest -m 'not integration'` for unit checks without PostgreSQL.
