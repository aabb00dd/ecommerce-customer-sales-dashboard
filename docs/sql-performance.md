# PostgreSQL query performance

## Measured result

The seller trend query applies the delivered status, seller and month predicates before daily aggregation. A window function computes cumulative revenue across those daily totals. The dbt Gold item table now creates a partial covering index whose keys are `seller_key, order_date` and whose included field is `item_revenue`. The predicate is `order_status = 'delivered'`. The existing unique and single-column indexes remain available for other grains and predicates.

| Query | Original median | With candidate index | Change | Representative plan |
|---|---:|---:|---:|---|
| Highest-volume delivered seller, July 2018 daily revenue and cumulative window | 0.570 ms | 0.081 ms | 85.8% lower | Bitmap index intersection and heap scan to an index-only scan. Local hits fell from 214 to 5. |
| All-time delivered seller revenue ranking, top 20 | 35.412 ms | 35.104 ms | 0.9% lower | Both used a sequential scan. Local reads were 3,584 and 3,521 respectively. |

Both phases returned identical ordered result sets. The 0.9% change in the broad scan is small and the samples overlap. The selective result applies to the measured seller and month. [Executed plans, buffers, and all samples](evidence/sql/postgres-seller-plans.json) · [dbt index definition](../analytics/models/gold/fact_order_items.sql) · [SQL trend query](../analytics/analyses/seller_delivery_trend.sql)

## Method and reproduction

The benchmark runs against 112,650 Gold item rows on local PostgreSQL 17.12. It copies the items into a session-local table and recreates the original four indexes. It warms each query twice, captures 11 `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` executions, adds the index, then runs the same queries and parameters again. Both phases use vacuum/analyze, disabled JIT and disabled parallel workers. The saved plan has the median execution time for its phase. PostgreSQL reports local buffers for the temporary table. Shared buffers, cold-cache latency, BI network latency, write cost, and production concurrency are outside this comparison. The plan redacts the seller identifier.

After publishing Gold, set the connection environment for a role allowed to create session-local temporary tables. Run from the repository root:

```sh
uv run --locked python benchmarks/run.py --out /tmp/olist-seller-plans.json
```

The existing order model aggregates items and reviews at order grain before joining them. The trend query applies its selective predicates before aggregating and running the window. Partitioning the 112,650-row item table would add maintenance and would leave the all-time ranking scanning multiple partitions. A materialized seller rollup could help repeated broad rankings at higher usage, with refresh and consistency costs. Gold already materializes the tested dimensional tables on publication. This change adds the measured index and leaves those architectural choices for a workload that demonstrates the need.
