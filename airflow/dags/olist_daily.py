"""Scheduled discovery of atomically delivered historical Olist batches."""

import subprocess
from datetime import UTC, datetime, timedelta

from airflow.sdk import dag, task


@dag(
    dag_id="olist_daily",
    schedule="0 6 * * *",
    start_date=datetime(2025, 1, 1, tzinfo=UTC),
    catchup=False,
    max_active_runs=1,
    tags=["olist", "data-platform"],
)
def daily():
    @task(retries=2, retry_delay=timedelta(minutes=3), retry_exponential_backoff=True)
    def publish_ready_batches():
        subprocess.run(
            [
                "/opt/olist-venv/bin/python",
                "-m",
                "olist_pipeline.cli",
                "run-inbox",
                "--limit",
                "7",
            ],
            cwd="/app",
            check=True,
        )

    publish_ready_batches()


daily()
