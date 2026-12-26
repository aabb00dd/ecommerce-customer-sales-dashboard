"""Run an immutable batch, prepare a replay inbox, or process ready arrivals."""

import argparse
import hashlib
import json
import os
import subprocess
import urllib.request
import uuid
from datetime import date
from pathlib import Path

import psycopg

from . import bronze, warehouse
from .replay import replay
from .silver import spark_session, transform

ROOT = Path(os.getenv("OLIST_PROJECT_DIR", Path(__file__).resolve().parents[2]))
LOCK = 275928145
DBT_ENV = "DBT_ENV_SECRET_PG_PASSWORD"


def log(event: str, **fields: object) -> None:
    print(json.dumps({"event": event, **fields}, default=str), flush=True)


def alert(event: str, **attributes: object) -> None:
    webhook = os.getenv("OLIST_ALERT_WEBHOOK")
    if webhook:
        try:
            request = urllib.request.Request(
                webhook,
                data=json.dumps({"event": event, **attributes}, default=str).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=5) as response:
                log("alert_sent", status=response.status)
        except Exception as error:
            log("alert_delivery_failed", error_type=type(error).__name__)


def build_gold(connection: psycopg.Connection) -> None:
    connection.execute("drop schema if exists gold_build cascade")
    project = ROOT / "analytics"
    env = os.environ.copy()
    env[DBT_ENV] = env.get(DBT_ENV, env.get("PGPASSWORD", ""))
    env["OLIST_DBT_SCHEMA"] = "gold_build"
    command = [
        "dbt",
        "--log-format",
        "json",
        "build",
        "--project-dir",
        str(project),
        "--profiles-dir",
        str(project),
    ]
    subprocess.run(command, env=env, check=True)


def run_batch(
    source: Path, lake: Path, batch: date, *, backfill: bool = False, late_days: int = 7
) -> str:
    attempt = uuid.uuid4()
    with psycopg.connect(autocommit=True) as connection:
        if not connection.execute(
            "select pg_try_advisory_lock(%s)", (LOCK,)
        ).fetchone()[0]:
            raise RuntimeError("Another Olist batch owns the PostgreSQL advisory lock")
        warehouse.initialize(connection, ROOT / "infra" / "operations.sql")
        connection.execute(
            """
            update pipeline_ops.attempt set status = 'interrupted', finished_at = now()
            where status = 'running'
            """
        )
        connection.execute(
            "insert into pipeline_ops.attempt (attempt_id, batch_date, status, step) values (%s,%s,'running','preflight')",
            (attempt, batch),
        )
        log("batch_started", batch=batch, attempt=attempt, backfill=backfill)
        step = "preflight"
        try:
            watermark = connection.execute(
                "select max(batch_date) from pipeline_ops.batch where stage = 'published'"
            ).fetchone()[0]
            current = connection.execute(
                "select fingerprint, stage from pipeline_ops.batch where batch_date = %s",
                (batch,),
            ).fetchone()
            unfinished = connection.execute(
                "select batch_date from pipeline_ops.batch where stage = 'silver' and batch_date <> %s",
                (batch,),
            ).fetchone()
            if unfinished and not (current and current[1] == "published"):
                raise RuntimeError(
                    f"Resume unpublished batch {unfinished[0]} before taking another batch"
                )
            if (
                not current
                and watermark
                and (watermark - batch).days > late_days
                and not backfill
            ):
                raise ValueError(
                    f"{batch} is outside the {late_days}-day watermark window ({watermark}); use --backfill"
                )
            step = "bronze"
            manifest = bronze.land(
                source, lake, batch, require_full=watermark is None and not current
            )
            fingerprint = hashlib.sha256(
                json.dumps(manifest["sha256"], sort_keys=True).encode()
            ).hexdigest()
            if current and current[0] != fingerprint:
                raise ValueError(f"PostgreSQL fingerprint differs for {batch}")
            if current and current[1] == "published":
                connection.execute(
                    "update pipeline_ops.attempt set status='skipped', step=%s, finished_at=now() where attempt_id=%s",
                    (step, attempt),
                )
                log("batch_skipped", batch=batch, attempt=attempt, watermark=watermark)
                return "skipped"
            if current is None:
                step = "spark"
                spark = spark_session()
                try:
                    path = transform(spark, lake, manifest)
                finally:
                    spark.stop()
                step = "silver"
                is_backfill = backfill or bool(watermark and batch <= watermark)
                warehouse.apply_silver(
                    connection, path, batch, manifest, fingerprint, is_backfill
                )
            step = "dbt"
            build_gold(connection)
            step = "publish"
            quality = warehouse.publish(
                connection, batch, attempt, os.getenv("OLIST_GOLD_READER")
            )
            log("batch_published", batch=batch, attempt=attempt, quality=quality)
            if quality["volume_warnings"] or quality["pending_relationships"]:
                alert(
                    "olist_quality_warning",
                    batch=batch,
                    pending=quality["pending_relationships"],
                    volume_warnings=quality["volume_warnings"],
                )
            return "succeeded"
        except Exception as error:
            connection.execute(
                """
                update pipeline_ops.attempt set status='failed', step=%s, error_type=%s, finished_at=now()
                where attempt_id=%s
                """,
                (step, type(error).__name__, attempt),
            )
            log(
                "batch_failed",
                batch=batch,
                attempt=attempt,
                step=step,
                error_type=type(error).__name__,
            )
            alert(
                "olist_batch_failed",
                batch=batch,
                attempt=attempt,
                step=step,
                error_type=type(error).__name__,
            )
            raise


def run_inbox(inbox: Path, lake: Path, limit: int, late_days: int) -> None:
    with psycopg.connect(autocommit=True) as connection:
        warehouse.initialize(connection, ROOT / "infra" / "operations.sql")
        prior = dict(
            connection.execute("select batch_date, stage from pipeline_ops.batch")
        )
    ready = {}
    for folder in sorted(inbox.glob("*/_READY")):
        batch = date.fromisoformat(folder.parent.name)
        if prior.get(batch) != "published":
            ready[batch] = folder.parent
    pending = next((batch for batch, stage in prior.items() if stage == "silver"), None)
    if pending and pending not in ready:
        raise RuntimeError(
            f"Retry {pending} using its original input before processing the inbox"
        )
    for batch in sorted(ready, key=lambda day: (day != pending, day))[:limit]:
        run_batch(ready[batch], lake, batch, late_days=late_days)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    full = commands.add_parser("run")
    full.add_argument("--batch", required=True, type=date.fromisoformat)
    full.add_argument("--input", type=Path, default=Path("data/raw"))
    full.add_argument("--backfill", action="store_true")
    inbox = commands.add_parser("run-inbox")
    inbox.add_argument("--inbox", type=Path, default=Path("data/inbox"))
    inbox.add_argument("--limit", type=int, default=1)
    for command in (full, inbox):
        command.add_argument("--lake", type=Path, default=Path("data/lake"))
        command.add_argument("--late-days", type=int, default=7)
    prepare = commands.add_parser("prepare-replay")
    prepare.add_argument("--input", type=Path, default=Path("data/raw"))
    prepare.add_argument("--inbox", type=Path, default=Path("data/inbox"))
    prepare.add_argument("--bootstrap-through", type=date.fromisoformat, required=True)
    prepare.add_argument("--daily-through", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    if args.command == "prepare-replay":
        batches = replay(
            args.input, args.inbox, args.bootstrap_through, args.daily_through
        )
        log("replay_prepared", batches=batches)
    elif args.late_days < 0:
        parser.error("--late-days must be nonnegative")
    elif args.command == "run":
        run_batch(
            args.input,
            args.lake,
            args.batch,
            backfill=args.backfill,
            late_days=args.late_days,
        )
    elif args.limit < 1:
        parser.error("--limit must be positive")
    else:
        run_inbox(args.inbox, args.lake, args.limit, args.late_days)


if __name__ == "__main__":
    main()
