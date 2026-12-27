"""Recompute report interaction checkpoints from the full Olist Gold release."""

import argparse
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from reconcile_export import mean, read_rows


def delivered_revenue(items: list[dict]) -> Decimal:
    return sum((item["item_revenue"] for item in items), start=Decimal(0))


def top_groups(items: list[dict], field: str, limit: int) -> list[str]:
    totals = defaultdict(Decimal)
    for item in items:
        totals[item[field]] += item["item_revenue"]
    return sorted(totals, key=lambda group: (-totals[group], group))[:limit]


def check_cohort(
    items: list[dict], orders: dict, field: str, groups: list[str]
) -> dict:
    for group in groups:
        lines = [item for item in items if item[field] == group]
        order_ids = {item["order_id"] for item in lines}
        if len(order_ids) == len(lines):
            continue
        scores = [orders[key]["order_review_score"] for key in sorted(order_ids)]
        reviewed = [score for score in scores if score is not None]
        item_scores = [orders[item["order_id"]]["order_review_score"] for item in lines]
        line_weighted = mean([score for score in item_scores if score is not None])
        review_score = mean(reviewed)
        if review_score == line_weighted:
            continue
        eligible = [
            orders[key]["delivered_on_time"]
            for key in order_ids
            if orders[key]["delivered_on_time"] is not None
        ]
        return {
            "group": group,
            "items": len(lines),
            "orders": len(order_ids),
            "review_score": review_score,
            "line_weighted_review_score": line_weighted,
            "low_scoring_orders": sum(0 < score <= 2 for score in reviewed),
            "eligible_orders": len(eligible),
            "on_time_rate": Decimal(sum(eligible)) / len(eligible),
        }
    raise ValueError(f"No repeat-item review cohort found for {field}")


def check(directory: Path) -> dict:
    locations = {
        row["location_key"]: row["state"]
        for row in read_rows(directory, "dim_location", ["location_key", "state"])
    }
    categories = {
        row["product_key"]: row["product_category"]
        for row in read_rows(
            directory, "dim_products", ["product_key", "product_category"]
        )
    }
    order_rows = read_rows(
        directory,
        "fact_orders",
        [
            "order_id",
            "order_status",
            "order_date",
            "location_key",
            "customer_key",
            "order_review_score",
            "delivered_on_time",
        ],
    )
    orders = {row["order_id"]: row for row in order_rows}
    assert len(orders) == len(order_rows), "The order fact must have one row per order"
    items = [
        {**row, "category": categories[row["product_key"]]}
        for row in read_rows(
            directory,
            "fact_order_items",
            [
                "order_id",
                "order_status",
                "order_date",
                "location_key",
                "item_revenue",
                "product_key",
                "seller_key",
            ],
        )
        if row["order_status"] == "delivered"
    ]

    def july_sao_paulo(row: dict) -> bool:
        return (
            date(2018, 7, 1) <= row["order_date"] <= date(2018, 7, 31)
            and locations[row["location_key"]] == "SP"
        )

    july_items = [item for item in items if july_sao_paulo(item)]
    july_orders = sum(
        order["order_status"] == "delivered" and july_sao_paulo(order)
        for order in orders.values()
    )
    july_revenue = delivered_revenue(july_items)
    assert (july_orders, july_revenue) == (2715, Decimal("371820.82"))

    rankings = {}
    cohorts = {}
    for field, limit in (("category", 10), ("product_key", 20), ("seller_key", 20)):
        overall, filtered = (
            top_groups(items, field, limit),
            top_groups(july_items, field, limit),
        )
        assert len(overall) == len(filtered) == limit and overall != filtered, field
        rankings[field] = {
            "top_n": limit,
            "full_first": overall[0],
            "scoped_first": filtered[0],
            "groups_replaced": len(set(overall) - set(filtered)),
        }
        if field != "category":
            cohorts[field] = check_cohort(items, orders, field, overall)

    month_totals = defaultdict(Decimal)
    for item in items:
        month_totals[item["order_date"].strftime("%Y-%m")] += item["item_revenue"]
    july, prev_july, june = (
        month_totals[month] for month in ("2018-07", "2017-07", "2018-06")
    )
    assert (july, prev_july, june) == (
        Decimal("1027807.28"),
        Decimal("566299.08"),
        Decimal("1011978.29"),
    )
    default_months = sorted(
        month for month in month_totals if "2017-08" <= month <= "2018-07"
    )
    assert len(default_months) == 12
    customers = {
        row["customer_key"]: row["customer_unique_id"]
        for row in read_rows(
            directory, "dim_customers", ["customer_key", "customer_unique_id"]
        )
    }
    delivered_customers = {
        customers[order["customer_key"]]
        for order in orders.values()
        if order["order_status"] == "delivered"
        and date(2017, 8, 1) <= order["order_date"] <= date(2018, 7, 31)
    }
    projected_revenue = sum(month_totals[month] for month in default_months) / len(
        delivered_customers
    )
    assert projected_revenue.quantize(Decimal("0.01")) == Decimal("165.02")
    return {
        "sao_paulo_july_2018": {
            "delivered_orders": july_orders,
            "revenue": july_revenue,
        },
        "rankings": rankings,
        "item_cohorts": cohorts,
        "july_2018": {
            "yoy": (july - prev_july) / prev_july,
            "mom": (july - june) / june,
        },
        "projection_months": default_months,
        "projected_12_month_revenue_per_customer": projected_revenue,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "export_dir",
        type=Path,
        help="directory containing the full Gold Parquet release",
    )
    args = parser.parse_args()
    print(json.dumps(check(args.export_dir), default=str, indent=2))


if __name__ == "__main__":
    main()
