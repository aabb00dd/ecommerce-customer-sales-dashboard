import csv
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

from olist_pipeline.contracts import TABLES


def csv_rows(folder: Path, table: str, *rows: tuple) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    spec = TABLES[table]
    path = folder / spec.filename(table)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([column.name for column in spec.columns])
        writer.writerows(rows)
    return path


@pytest.fixture
def snapshot(tmp_path):
    root = tmp_path / "source"
    csv_rows(root, "geolocation", ("1234", "-23.5", "-46.6", " SÃO   Paulo ", "sp"))
    csv_rows(root, "category_translation", ("livros", "books"))
    csv_rows(
        root,
        "customers",
        ("c", "person", "01234", "São Paulo", "SP"),
        ("c2", "person", "01234", "São Paulo", "SP"),
    )
    csv_rows(root, "sellers", ("s", "01234", "São Paulo", "SP"))
    csv_rows(root, "products", ("p", "livros"))
    csv_rows(
        root,
        "orders",
        (
            "a",
            "c",
            "DELIVERED",
            "2018-01-05",
            "",
            "",
            "2018-01-08 16:00:00",
            "2018-01-08",
        ),
        ("b", "c2", "canceled", "2018-01-05", "", "", "", "2018-01-10"),
        ("c", "c", "delivered", "2018-01-06", "", "", "2018-01-09", "bad-date"),
        ("x", "c", "delivered", "2018-02-02", "", "", "2018-02-04", "2018-02-05"),
        ("bad", "c", "delivered", "2018-02-30", "", "", "", ""),
    )
    csv_rows(
        root,
        "order_items",
        ("a", 1, "p", "s", "", 10, 1),
        ("a", 1, "p", "s", "", 10, 1),
        ("a", 2, "p", "s", "", 20, 2),
        ("b", 1, "p", "s", "", 100, 0),
        ("c", 1, "p", "s", "", -10, 0),
        ("late", 1, "p", "s", "", 30, 3),
    )
    csv_rows(
        root,
        "order_payments",
        ("a", 1, "voucher", 1, 5),
        ("a", 2, "credit_card", 2, 28),
    )
    csv_rows(
        root,
        "order_reviews",
        ("a", "review1", 1, "2018-01-08", "2018-01-10"),
        ("a", "review2", 3, "2018-01-08", "2018-01-10"),
        ("a", "invalid", 9, "2018-01-08", "2018-01-10"),
        ("late", "review1", 5, "2018-01-11", "2018-01-12"),
    )
    return root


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
