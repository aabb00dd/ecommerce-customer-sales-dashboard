import json
import os
import uuid
from datetime import date
from decimal import Decimal

import psycopg
import pyarrow.parquet as pq
import pytest
from conftest import csv_rows
from psycopg import sql

from olist_pipeline import cli, export

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("OLIST_INTEGRATION") != "1", reason="requires PostgreSQL and Java"
    ),
]


@pytest.fixture
def database(monkeypatch, tmp_path):
    name = f"olist_test_{uuid.uuid4().hex[:12]}"
    # Isolate test input, warehouse schemas and dbt output from developer state.
    with psycopg.connect(autocommit=True) as admin:
        admin.execute(sql.SQL("create database {}").format(sql.Identifier(name)))
        monkeypatch.setenv("PGDATABASE", name)
        monkeypatch.setenv("DBT_LOG_PATH", str(tmp_path / "logs"))
        monkeypatch.setenv("DBT_TARGET_PATH", str(tmp_path / "dbt"))
        monkeypatch.delenv("OLIST_ALERT_WEBHOOK", raising=False)
        with psycopg.connect(autocommit=True) as connection:
            yield connection
        admin.execute(sql.SQL("drop database {}").format(sql.Identifier(name)))


def test_batch_lifecycle(snapshot, tmp_path, database, monkeypatch):
    lake = tmp_path / "lake"
    first = date(2018, 2, 3)
    assert cli.run_batch(snapshot, lake, first) == "succeeded"
    query = """
        select orders, delivered_orders, delivered_revenue, payments, payment_value,
               review_responses, average_order_review, timeliness_eligible, on_time_orders
        from gold.kpi_reconciliation
    """
    initial = database.execute(query).fetchone()
    assert initial == (4, 3, 33, 2, 33, 2, 2, 2, 2)
    assert (
        database.execute("select count(*) from gold.dq_relationships").fetchone()[0]
        == 2
    )
    assert database.execute(
        "select city, latitude from gold.dim_location"
    ).fetchone() == ("sao paulo", Decimal("-23.500000"))
    issue_codes = {
        row[0]
        for row in database.execute("select codes from pipeline_ops.record_issue")
    }
    assert issue_codes == {
        "duplicate_key",
        "invalid:price",
        "invalid:review_score",
        "invalid:order_estimated_delivery_date",
        "invalid:order_purchase_timestamp",
    }
    assert cli.run_batch(snapshot, lake, first) == "skipped"
    assert database.execute(query).fetchone() == initial

    # Competing writers fail immediately and cannot start a second mutation.
    database.execute("select pg_advisory_lock(%s)", (cli.LOCK,))
    with pytest.raises(RuntimeError, match="owns the PostgreSQL advisory lock"):
        cli.run_batch(snapshot, lake, first)
    database.execute("select pg_advisory_unlock(%s)", (cli.LOCK,))

    new_batch = date(2018, 2, 4)
    inbox = tmp_path / "inbox"
    arrival = inbox / new_batch.isoformat()
    csv_rows(
        arrival,
        "orders",
        ("late", "c", "delivered", "2018-01-05", "", "", "2018-01-12", "2018-01-09"),
    )
    (arrival / "_READY").touch()
    real_dbt = cli.build_gold

    def broken_build(_):
        raise RuntimeError("controlled failure after Silver commit")

    monkeypatch.setattr(cli, "build_gold", broken_build)
    with pytest.raises(RuntimeError, match="controlled failure"):
        cli.run_inbox(inbox, lake, 1, 7)
    assert database.execute(query).fetchone() == initial
    assert database.execute(
        "select stage from pipeline_ops.batch where batch_date=%s", (new_batch,)
    ).fetchone() == ("silver",)
    with pytest.raises(RuntimeError, match="Resume unpublished"):
        cli.run_batch(snapshot, lake, date(2018, 2, 5))
    monkeypatch.setattr(cli, "build_gold", real_dbt)
    cli.run_inbox(inbox, lake, 1, 7)
    assert database.execute(query).fetchone() == (
        5,
        4,
        66,
        2,
        33,
        3,
        Decimal("3.5000"),
        3,
        2,
    )
    assert (
        database.execute("select count(*) from gold.dq_relationships").fetchone()[0]
        == 0
    )
    assert cli.run_batch(arrival, lake, new_batch) == "skipped"

    historical = tmp_path / "historical"
    csv_rows(
        historical,
        "order_payments",
        ("a", 1, "voucher", 1, 500),
        ("late", 1, "voucher", 1, 33),
    )
    old_batch = date(2018, 1, 15)
    with pytest.raises(ValueError, match="outside the 7-day watermark"):
        cli.run_batch(historical, lake, old_batch)
    assert cli.run_batch(historical, lake, old_batch, backfill=True) == "succeeded"
    assert database.execute(query).fetchone() == (
        5,
        4,
        66,
        3,
        66,
        3,
        Decimal("3.5000"),
        3,
        2,
    )
    assert database.execute(
        "select max(batch_date) from pipeline_ops.batch where stage='published'"
    ).fetchone() == (new_batch,)
    assert database.execute(
        "select (quality -> 'tables' -> 'order_payments' ->> 'older_keys_ignored')::int from pipeline_ops.batch where batch_date=%s",
        (old_batch,),
    ).fetchone() == (1,)
    assert database.execute(
        "select count(*) from pipeline_ops.attempt where status='failed'"
    ).fetchone() == (3,)

    assert database.execute(
        "select (quality -> 'exceptions' ->> 'unknown_delivery_timeliness')::int "
        "from pipeline_ops.batch where batch_date=%s",
        (old_batch,),
    ).fetchone() == (1,)
    release = export.export_release(tmp_path / "exports")
    manifest = json.loads((release / "_READY.json").read_text())
    assert manifest["batch"] == old_batch.isoformat()
    assert manifest["tables"]["fact_orders"] == 5
    for table, count in manifest["tables"].items():
        assert pq.read_metadata(release / f"{table}.parquet").num_rows == count
    assert export.export_release(tmp_path / "exports") == release
