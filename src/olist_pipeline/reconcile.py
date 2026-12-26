"""Independently reconcile a complete Olist snapshot against published Gold."""

import argparse
import csv
import json
from collections import Counter
from collections.abc import Iterator
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .contracts import TABLES


def rows(directory: Path, table: str) -> Iterator[dict[str, str]]:
    with (directory / TABLES[table].filename(table)).open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        yield from csv.DictReader(stream)


def rounded(value: Decimal, digits: int = 4) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)


def direct_metrics(directory: Path) -> dict:
    orders = {r["order_id"]: r for r in rows(directory, "orders")}
    if len(orders) != sum(1 for _ in rows(directory, "orders")):
        raise ValueError("Full-source reconciliation expects unique source order IDs")
    delivered = {
        key for key, order in orders.items() if order["order_status"] == "delivered"
    }
    delivered_order_ids = set()
    revenue = Decimal(0)
    item_count = delivered_count = 0
    for item in rows(directory, "order_items"):
        item_count += 1
        if item["order_id"] in delivered:
            revenue += Decimal(item["price"]) + Decimal(item["freight_value"])
            delivered_count += 1
            delivered_order_ids.add(item["order_id"])

    payment_count = 0
    payment_total = Decimal(0)
    for payment in rows(directory, "order_payments"):
        payment_count += 1
        payment_total += Decimal(payment["payment_value"])

    response_count = 0
    review_scores = Counter()
    review_counts = Counter()
    for review in rows(directory, "order_reviews"):
        response_count += 1
        key = review["order_id"]
        if key in delivered:
            review_counts[key] += 1
            review_scores[key] += int(review["review_score"])

    eligible = on_time = 0
    durations = []
    for key in delivered:
        order = orders[key]
        purchase = datetime.fromisoformat(order["order_purchase_timestamp"])
        actual = order["order_delivered_customer_date"]
        estimate = order["order_estimated_delivery_date"]
        if actual and (received := datetime.fromisoformat(actual)) >= purchase:
            durations.append(
                Decimal(int((received - purchase).total_seconds())) / 86400
            )
            if (
                estimate
                and (promise := datetime.fromisoformat(estimate).date())
                >= purchase.date()
            ):
                eligible += 1
                on_time += received.date() <= promise

    return {
        "orders": len(orders),
        "delivered_orders": len(delivered),
        "delivered_orders_with_items": len(delivered_order_ids),
        "items": item_count,
        "delivered_items": delivered_count,
        "delivered_revenue": revenue,
        "delivered_order_total": revenue,
        "payments": payment_count,
        "payment_value": payment_total,
        "review_responses": response_count,
        "timeliness_eligible": eligible,
        "on_time_orders": on_time,
        "average_delivery_days": rounded(sum(durations) / len(durations))
        if durations
        else None,
        "average_order_review": rounded(
            sum(
                Decimal(review_scores[key]) / size
                for key, size in review_counts.items()
            )
            / len(review_counts)
        )
        if review_counts
        else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/raw"))
    args = parser.parse_args()
    expected = direct_metrics(args.input)
    with psycopg.connect(row_factory=dict_row) as connection:
        actual = connection.execute("select * from gold.kpi_reconciliation").fetchone()
    differences = {
        key: {"source": value, "gold": actual[key]}
        for key, value in expected.items()
        if value != actual[key]
    }
    print(
        json.dumps(
            {"metrics": actual, "differences": differences}, default=str, indent=2
        )
    )
    if differences:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
