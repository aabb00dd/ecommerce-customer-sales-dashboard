# Product category history

Run the optional dbt snapshot after publishing a batch. It reads the published `gold.dim_products` through dbt sources and uses the batch advisory lock to avoid running across a Gold publication.

```sh
docker compose run --rm pipeline python -m olist_pipeline.history
```

| Field or relation | Meaning |
|---|---|
| `product_key` | Natural Olist product business key. |
| `dbt_scd_id` | Unique surrogate key for a product version. |
| `dbt_valid_from` | Inclusive UTC observation time for the version. |
| `dbt_valid_to` | Exclusive end time. A null is the current record. |
| `product_history.product_history` | Persistent dbt snapshot kept outside the atomically replaced Gold schema. |
| `history_analysis.fact_item_product_asof` | Materialized analytical copy of the item grain, optionally enriched with the category version observed at purchase. |

The dbt check strategy opens a version when the normalized product category changes. Unchanged rows preserve their version key, new products open a first version, and a missing product leaves its last observed version because the dataset lacks delete events. Unique indexes guard the surrogate key, product start time and current row. A dbt window test checks for gaps, overlaps and duplicate open intervals, and a fact test checks that enrichment preserves the item grain.

The fact join is half-open. It uses the new version at the exact boundary and keeps the item with a null history key when no recorded version applies. The materialized table has no view dependency that could block a later Gold publication. Rebuild it after a subsequent publish if you use it for analysis. Its tables stay outside the canonical Power BI and Parquet contracts.

The snapshot captures when a real warehouse observation was made. An initial live snapshot taken today cannot establish categories at Olist purchase dates from 2016–2018. The integration fixture supplies explicitly simulated 2018 observation dates in an isolated database. It checks insertion, an update, unchanged rows, history preservation, an exact boundary join, an unmatched prehistory fact and repeated execution. Use the simulation clock only in tests.

```sh
docker compose run --rm -e OLIST_INTEGRATION=1 pipeline pytest \
  -k product_history_simulated_changes -q
```
