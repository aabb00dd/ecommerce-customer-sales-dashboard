"""Compute a Gold-side reference for the July 2018 São Paulo DAX smoke query."""

import argparse
import json
import re
from decimal import Decimal
from pathlib import Path

TMDL = Path(__file__).parents[1] / "Olist.SemanticModel/definition/tables/Metrics.tmdl"
QUERY = Path(__file__).with_name("scoped-measures.dax")


def measure_names():
    return re.findall(r"^\s*measure '([^']+)'", TMDL.read_text(), re.M)


def check_coverage():
    references = re.findall(r'"([^"]+)",\s*\[([^\]]+)\]', QUERY.read_text())
    assert all(label == name for label, name in references)
    assert sorted(name for _, name in references) == sorted(measure_names())


def calculate(release):
    import pandas as pd

    def read(table):
        return pd.read_parquet(release / f"{table}.parquet")

    state_keys = set(read("dim_location").query('state == "SP"')["location_key"])
    customers = read("dim_customers").set_index("customer_key")["customer_unique_id"]

    def state(table):
        frame = read(table)
        frame = frame.loc[frame["location_key"].isin(state_keys)].copy()
        frame["order_date"] = pd.to_datetime(frame["order_date"])
        return frame

    def dates(frame, start, end):
        return frame.loc[(frame["order_date"] >= start) & (frame["order_date"] < end)]

    def july(frame):
        return dates(frame, "2018-07-01", "2018-08-01")

    def delivered(frame):
        return frame.loc[frame["order_status"] == "delivered"]

    def average(values):
        values = values.dropna()
        return sum(values) / len(values) if len(values) else None

    orders = july(state("fact_orders"))
    all_items = state("fact_order_items")
    items = july(all_items)
    current = delivered(orders)
    sold = delivered(items)
    ontime = orders["delivered_on_time"]
    eligible = orders.loc[ontime.notna()]
    cohort = orders.loc[orders["order_id"].isin(items["order_id"])]
    cohort_time = cohort["delivered_on_time"]
    people = current["customer_key"].map(customers).value_counts()
    revenue = sum(sold["item_revenue"])
    prior_year = sum(
        delivered(dates(all_items, "2017-07-01", "2017-08-01"))["item_revenue"]
    )
    prior_month = sum(
        delivered(dates(all_items, "2018-06-01", "2018-07-01"))["item_revenue"]
    )
    aov_orders = int((current["item_count"] > 0).sum())
    returning = int((people >= 2).sum())
    reviews = delivered(july(state("fact_reviews")))

    def calendar_days(column):
        times = pd.to_datetime(eligible[column]).dt.normalize() - eligible["order_date"]
        return float(times.dt.days.mean())

    return {
        "All Orders": len(orders),
        "Delivered Orders": len(current),
        "Delivered Orders With Items": aov_orders,
        "Delivered Revenue": revenue,
        "Average Order Value": revenue / aov_orders,
        "Prior Year Revenue": prior_year,
        "Revenue YoY": (revenue - prior_year) / prior_year,
        "Prior Month Revenue": prior_month,
        "Revenue MoM": (revenue - prior_month) / prior_month,
        "Revenue 30 Day Daily Average": sum(
            delivered(dates(all_items, "2018-07-02", "2018-08-01"))["item_revenue"]
        )
        / 30,
        "Delivered Customers": len(people),
        "Returning Customers": returning,
        "Repeat Purchase Rate": returning / len(people),
        "Projected 12 Month Revenue per Customer": 12 * revenue / len(people),
        "Order Review Score": average(current["order_review_score"]),
        "Delivered Review Responses": len(reviews),
        "Average Delivery Days": average(orders["delivery_days"]),
        "Average Promised Days": calendar_days("order_estimated_delivery_date"),
        "Comparable Actual Days": calendar_days("order_delivered_customer_date"),
        "Timeliness Eligible Orders": len(eligible),
        "On Time Orders": int(ontime.eq(True).sum()),  # noqa: E712
        "Late Orders": int(ontime.eq(False).sum()),  # noqa: E712
        "On Time Delivery Rate": float(ontime.eq(True).sum() / len(eligible)),  # noqa: E712
        "Late Delivery Rate": float(ontime.eq(False).sum() / len(eligible)),  # noqa: E712
        "Delivered Items": len(sold),
        "Average Item Price": average(sold["price"]),
        "Item Cohort Review Score": average(delivered(cohort)["order_review_score"]),
        "Item Cohort On Time Rate": float(
            cohort_time.eq(True).sum() / cohort_time.count()
        ),  # noqa: E712
        "Item Cohort Eligible Orders": int(cohort_time.count()),
        "Item Cohort Low Scoring Orders": int(
            delivered(cohort)["order_review_score"]
            .dropna()
            .between(Decimal("0.000001"), 2)
            .sum()
        ),
        "Total Payment Value": sum(july(state("fact_payments"))["payment_value"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, nargs="?")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    check_coverage()
    if args.release is None:
        print(
            f"The DAX smoke query covers all {len(measure_names())} declared measures."
        )
        return
    values = calculate(args.release)
    assert list(values) == measure_names()
    result = json.dumps(values, default=str, indent=2, allow_nan=False) + "\n"
    if args.out:
        args.out.write_text(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
