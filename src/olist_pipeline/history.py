"""Capture observed product category versions alongside the published warehouse."""

import os
import subprocess

import psycopg

from .cli import DBT_ENV, LOCK, ROOT


def build_history() -> None:
    with psycopg.connect(autocommit=True) as db:
        if not db.execute("select pg_try_advisory_lock(%s)", (LOCK,)).fetchone()[0]:
            raise RuntimeError("Another Olist batch owns the PostgreSQL advisory lock")
        project = str(ROOT / "analytics")
        env = os.environ.copy()
        env[DBT_ENV] = env.get(DBT_ENV, env.get("PGPASSWORD", ""))
        env["OLIST_DBT_SCHEMA"] = "history_analysis"
        subprocess.run(
            [
                "dbt",
                "build",
                "--project-dir",
                project,
                "--profiles-dir",
                project,
                "--vars",
                '{"enable_product_history": true}',
                "--select",
                "tag:product_history",
            ],
            env=env,
            check=True,
        )


if __name__ == "__main__":
    build_history()
