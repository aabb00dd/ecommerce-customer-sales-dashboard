"""Compare the original and tested Gold indexes on a session-local PostgreSQL copy."""

import argparse
import json
import re
from pathlib import Path
from statistics import median

import psycopg

SELLER_TREND = """
with daily as (
    select order_date, sum(item_revenue) as revenue
    from olist_bench_items
    where order_status='delivered' and seller_key=%s
      and order_date >= date '2018-07-01' and order_date < date '2018-08-01'
    group by order_date
)
select order_date, revenue,
       sum(revenue) over (order by order_date rows unbounded preceding) as cumulative_revenue
from daily order by order_date
"""
SELLER_RANK = """
select seller_key, sum(item_revenue) as revenue
from olist_bench_items where order_status='delivered'
group by seller_key order by revenue desc, seller_key limit 20
"""
INDEX = """create index bench_delivered_seller_date on olist_bench_items
    (seller_key, order_date) include (item_revenue) where order_status='delivered'"""


def measure(db, query, values, runs):
    db.execute(query, values).fetchall()
    db.execute(query, values).fetchall()
    plans = [
        db.execute(
            "explain (analyze, buffers, format json) " + query, values
        ).fetchone()[0][0]
        for _ in range(runs)
    ]
    representative = sorted(plans, key=lambda p: p["Execution Time"])[runs // 2]
    return {
        "median_ms": median(p["Execution Time"] for p in plans),
        "sample_ms": [p["Execution Time"] for p in plans],
        "buffers": {k: v for k, v in representative["Plan"].items() if "Blocks" in k},
        "plan": representative,
    }


def benchmark(runs):
    with psycopg.connect(autocommit=True) as db:
        db.execute("set jit=off")
        db.execute("set max_parallel_workers_per_gather=0")
        db.execute("create temp table olist_bench_items as table gold.fact_order_items")
        db.execute("create unique index on olist_bench_items (order_id, order_item_id)")
        for column in ("seller_key", "product_key", "order_date"):
            db.execute(f"create index on olist_bench_items ({column})")
        db.execute("vacuum analyze olist_bench_items")
        seller, count = db.execute("""
            select seller_key, count(*) from olist_bench_items
            where order_status='delivered'
            group by seller_key order by count(*) desc, seller_key limit 1
        """).fetchone()
        queries = {
            "seller_july_trend": (SELLER_TREND, (seller,)),
            "full_seller_ranking": (SELLER_RANK, ()),
        }
        expected = {
            name: db.execute(query, values).fetchall()
            for name, (query, values) in queries.items()
        }
        baseline = {
            name: measure(db, query, values, runs)
            for name, (query, values) in queries.items()
        }
        db.execute(INDEX)
        db.execute("vacuum analyze olist_bench_items")
        results = {}
        for name, (query, values) in queries.items():
            assert db.execute(query, values).fetchall() == expected[name], name
            before, after = baseline[name], measure(db, query, values, runs)
            results[name] = {
                "baseline": before,
                "candidate": after,
                "same_results": True,
                "percentage_reduction": 100
                * (1 - after["median_ms"] / before["median_ms"]),
                "result_rows": len(expected[name]),
            }
        return {
            "postgresql": db.execute("show server_version").fetchone()[0],
            "gold_items": db.execute(
                "select count(*) from olist_bench_items"
            ).fetchone()[0],
            "seller_delivered_items": count,
            "runs_per_phase": runs,
            "queries": results,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=11)
    args = parser.parse_args()
    if args.runs < 3 or args.runs % 2 == 0:
        parser.error("--runs needs an odd integer of at least three")
    result = benchmark(args.runs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(result, indent=2)
    sanitized = re.sub(r"'[0-9a-f]{32}'", "'[seller key redacted]'", encoded)
    args.out.write_text(sanitized + "\n")


if __name__ == "__main__":
    main()
