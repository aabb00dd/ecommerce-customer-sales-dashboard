import runpy
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd
import pytest

SQL = Path(__file__).resolve().parents[1] / "sql"


def run_script(monkeypatch, script, *args):
    monkeypatch.setattr(sys, "argv", [script, *map(str, args)])
    runpy.run_path(str(SQL / script), run_name="__main__")


@pytest.fixture
def olist(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    tables = {
        "customers": (
            "customer_id,customer_unique_id,customer_city,customer_state\nc1,u1,city,SP\nc2,u2,city,SP"
        ),
        "geolocation": "geolocation_zip_code_prefix\n10000",
        "order_items": (
            "order_id,order_item_id,product_id,seller_id,price,freight_value\n"
            "a,1,p,s,10,1\na,2,p,s,20,2\nb,1,p,s,30,3\nc,1,p,s,40,4\nx,1,p,s,1000,0"
        ),
        "order_payments": (
            "order_id,payment_type,payment_value,payment_installments\na,voucher,5,1\na,card,28,2"
        ),
        "order_reviews": "order_id,review_score\na,1\na,3\nb,5",
        "orders": (
            "order_id,customer_id,order_status,order_purchase_timestamp,order_approved_at,"
            "order_delivered_carrier_date,order_delivered_customer_date,order_estimated_delivery_date\n"
            "a,c1,delivered,2018-01-01,,,2018-01-03 14:30:00,2018-01-03 00:00:00\n"
            "b,c2,delivered,2018-01-01,,,2018-01-04,\n"
            "c,c2,delivered,2018-01-01,,,2018-01-04,2018-01-03\n"
            "missing,c2,delivered,2018-01-01,,,2018-01-04,2018-01-03\n"
            "x,c1,canceled,2018-01-01,,,,2018-01-03"
        ),
        "products": "product_id,product_category_name\np,livros",
        "sellers": "seller_id,seller_city,seller_state\ns,city,SP",
        "category_translation": "product_category_name,product_category_name_english\nlivros,books",
    }
    for table, rows in tables.items():
        name = (
            "product_category_name_translation.csv"
            if table == "category_translation"
            else f"olist_{table}_dataset.csv"
        )
        (raw / name).write_text(rows + "\n", encoding="utf-8")
    return raw, tmp_path / "db" / "olist.db", tmp_path / "exports"


def test_pipeline_preserves_item_and_order_grains(olist, monkeypatch):
    raw, database, output = olist
    run_script(
        monkeypatch, "01_create_database.py", "--raw-dir", raw, "--database", database
    )
    run_script(monkeypatch, "03_run_basic_checks.py", "--database", database)
    for _ in range(2):
        run_script(monkeypatch, "05_run_dashboard_view.py", "--database", database)
    run_script(
        monkeypatch,
        "08_export_dashboard_data.py",
        "--database",
        database,
        "--output-dir",
        output,
    )

    with closing(sqlite3.connect(database)) as conn:
        rows = conn.execute(
            "SELECT order_id, item_revenue, review_score, total_payment_value, delivered_on_time "
            "FROM dashboard_order_items ORDER BY order_id, order_item_id"
        ).fetchall()
        assert rows == [
            ("a", 11, 2, 33, 1),
            ("a", 22, 2, 33, 1),
            ("b", 33, 5, None, None),
            ("c", 44, None, None, 0),
        ]
        for script in ("06_kpi_queries.sql", "07_business_questions.sql"):
            queries = [q for q in (SQL / script).read_text().split(";") if q.strip()]
            results = [conn.execute(query).fetchall() for query in queries]
            if script.startswith("06"):
                assert results[0] == [(110, 3, 4)]
                assert results[2] == [(3.5,)]
                assert results[4] == [(50.0,)]

    assert len(list(output.glob("*.csv"))) == 7
    for name in ("category_revenue", "top_sellers"):
        summary = pd.read_csv(output / f"{name}.csv").iloc[0]
        assert summary["revenue"] == 110
        assert summary["orders"] == 3
        assert summary["order_items"] == 4
        assert summary["avg_review_score"] == 3.5


@pytest.mark.parametrize("problem", ["missing", "duplicate"])
def test_failed_load_preserves_existing_database(olist, monkeypatch, problem):
    raw, database, _ = olist
    run_script(
        monkeypatch, "01_create_database.py", "--raw-dir", raw, "--database", database
    )
    before = database.read_bytes()
    products = raw / "olist_products_dataset.csv"
    if problem == "missing":
        products.unlink()
        error = FileNotFoundError
    else:
        with products.open("a", encoding="utf-8") as file:
            file.write("p,duplicate\n")
        error = sqlite3.IntegrityError
    with pytest.raises(error):
        run_script(
            monkeypatch,
            "01_create_database.py",
            "--raw-dir",
            raw,
            "--database",
            database,
        )
    assert database.read_bytes() == before


def test_export_requires_views(olist, monkeypatch):
    raw, database, output = olist
    run_script(
        monkeypatch, "01_create_database.py", "--raw-dir", raw, "--database", database
    )
    with pytest.raises(ValueError, match="Create the dashboard views"):
        run_script(
            monkeypatch,
            "08_export_dashboard_data.py",
            "--database",
            database,
            "--output-dir",
            output,
        )
    assert not output.exists()


def test_checks_and_view_creation_require_an_existing_database(olist, monkeypatch):
    _, database, _ = olist
    database.parent.mkdir()
    for script in ("03_run_basic_checks.py", "05_run_dashboard_view.py"):
        with pytest.raises(
            sqlite3.OperationalError, match="unable to open database file"
        ):
            run_script(monkeypatch, script, "--database", database)
    assert not database.exists()
