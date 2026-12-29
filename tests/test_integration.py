import json
import os
from datetime import date
from decimal import Decimal

import pyarrow.parquet as pq
import pytest
from conftest import csv_rows

from olist_pipeline import cli, export

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("OLIST_INTEGRATION") != "1", reason="requires PostgreSQL and Java"
    ),
]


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


def test_product_history_simulated_changes(database, monkeypatch):
    import subprocess

    from olist_pipeline.history import build_history

    database.execute("""
        create schema gold;
        create table gold.dim_products (product_key text primary key, product_category text);
        create table gold.fact_order_items (order_id text, order_item_id integer, product_key text);
        create table gold.fact_orders (order_id text primary key, order_purchase_timestamp timestamp);
        insert into gold.dim_products values ('p','books'),('q','stationery');
        insert into gold.fact_orders values
            ('before','2018-01-01'),('first','2018-02-01'),('boundary','2018-03-01'),('new','2018-03-02');
        insert into gold.fact_order_items values
            ('before',1,'p'),('first',1,'p'),('boundary',1,'p'),('new',1,'r')
    """)
    env = {
        **os.environ,
        "OLIST_DBT_SCHEMA": "history_analysis",
        cli.DBT_ENV: os.getenv("PGPASSWORD", ""),
    }
    project = str(cli.ROOT / "analytics")

    def observe(when):
        subprocess.run(
            [
                "dbt",
                "build",
                "--project-dir",
                project,
                "--profiles-dir",
                project,
                "--vars",
                json.dumps(
                    {
                        "enable_product_history": True,
                        "product_history_test_time": when,
                    }
                ),
                "--select",
                "tag:product_history",
            ],
            env=env,
            check=True,
        )

    observe("2018-02-01")
    database.execute("""
        update gold.dim_products set product_category='media' where product_key='p';
        insert into gold.dim_products values ('r','toys')
    """)
    observe("2018-03-01")
    build_history()
    assert database.execute("""
        select product_key, product_category, dbt_valid_to is null
        from product_history.product_history order by product_key, dbt_valid_from
    """).fetchall() == [
        ("p", "books", False),
        ("p", "media", True),
        ("q", "stationery", True),
        ("r", "toys", True),
    ]
    assert dict(
        database.execute("""
        select order_id, product_category_asof from history_analysis.fact_item_product_asof
    """).fetchall()
    ) == {"before": None, "first": "books", "boundary": "media", "new": "toys"}
    assert (
        database.execute("""
        select count(distinct product_version_key) from history_analysis.fact_item_product_asof
    """).fetchone()[0]
        == 3
    )
