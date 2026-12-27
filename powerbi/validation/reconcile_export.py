"""Recalculate the report's nine full-snapshot KPIs from published Gold facts."""

import argparse
import json
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq

EXPECTED = {
    "Revenue": Decimal("15419773.75"),
    "Total Orders": 99441,
    "Delivered Orders": 96478,
    "AOV": Decimal("159.83"),
    "On Time Rate": Decimal("0.9323"),
    "Eligible Orders": 96470,
    "Delivered Items": 110197,
    "Average Delivery Days": Decimal("12.56"),
    "Average Review Score": Decimal("4.1562"),
}


def read_rows(directory: Path, table: str, columns: list[str]) -> list[dict]:
    return pq.read_table(directory / f"{table}.parquet", columns=columns).to_pylist()


def mean(values: list[Decimal]) -> Decimal:
    return sum(values, start=Decimal(0)) / len(values)


def full_snapshot(directory: Path) -> dict[str, int | Decimal]:
    orders = read_rows(
        directory,
        "fact_orders",
        [
            "order_status",
            "item_count",
            "delivery_days",
            "delivered_on_time",
            "order_review_score",
        ],
    )
    items = read_rows(directory, "fact_order_items", ["order_status", "item_revenue"])
    delivered_orders = [
        order for order in orders if order["order_status"] == "delivered"
    ]
    delivered_items = [item for item in items if item["order_status"] == "delivered"]
    eligible = [
        order["delivered_on_time"]
        for order in delivered_orders
        if order["delivered_on_time"] is not None
    ]
    revenue = sum((item["item_revenue"] for item in delivered_items), start=Decimal(0))
    return {
        "Revenue": revenue,
        "Total Orders": len(orders),
        "Delivered Orders": len(delivered_orders),
        "AOV": revenue / sum(order["item_count"] > 0 for order in delivered_orders),
        "On Time Rate": Decimal(sum(eligible)) / len(eligible),
        "Eligible Orders": len(eligible),
        "Delivered Items": len(delivered_items),
        "Average Delivery Days": mean(
            [
                order["delivery_days"]
                for order in delivered_orders
                if order["delivery_days"] is not None
            ]
        ),
        "Average Review Score": mean(
            [
                order["order_review_score"]
                for order in delivered_orders
                if order["order_review_score"] is not None
            ]
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "export_dir",
        type=Path,
        help="directory containing the full Gold Parquet release",
    )
    directory = parser.parse_args().export_dir
    actual = full_snapshot(directory)
    mismatches = {}
    for key, expected in EXPECTED.items():
        value = actual[key]
        compared = value.quantize(expected) if isinstance(value, Decimal) else value
        if compared != expected:
            mismatches[key] = {"expected": expected, "actual": value}
    print(
        json.dumps({"actual": actual, "mismatches": mismatches}, default=str, indent=2)
    )
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
