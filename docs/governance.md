# Data governance and source traceability

The [data dictionary](data-dictionary.md) contains dbt column descriptions and classifications. The [lineage diagram](lineage.md) records dependency edges generated from the dbt manifest, including the optional product snapshot. The [architecture](architecture.md) defines fact grains and publication semantics.

## Ownership and access

| Boundary | Accountable role | Access |
|---|---|---|
| Source files, Bronze and Silver | Pipeline owner | Ingestion and authorized maintenance. Keep review free text, precise coordinates and raw payloads out of public artifacts. |
| `pipeline_ops` and unresolved links | Pipeline owner and operations reviewer | Access for diagnosis and reconciliation. Row locators and business keys can reveal source records. |
| Published Gold | Warehouse owner and analytics maintainer | The publisher builds and validates Gold. Give report users the existing read-only role and document its grants. |
| Product history and Kafka simulation | Maintainers | Separate schemas. Grant access explicitly when required. The demo Kafka broker is local and unauthenticated within its Docker network. |
| Cloud and report access | Workspace owner | Preserve the scoped managed identity and HTTPS controls. Keep secrets in the service or local secret store. Use least privilege for cloud and BI consumers. |

The repository treats customer, order, review and seller identifiers as pseudonymous. Postal prefixes, geographic coordinates and derived location keys are location data. Payment amounts, prices and freight are financial data. Audit times and row coordinates are operational. Counts and reconciled benchmark totals can be shared as aggregates. Review comments are limited to Bronze. Combining pseudonymous IDs and locations still creates re-identification risk.

## Source mappings

| Olist source | Silver behavior | Gold destination |
|---|---|---|
| Orders | Parse purchase and delivery timestamps, validate IDs and statuses, retain the latest logical batch. | `fact_orders` at order grain. Valid delivery dates determine the timeliness denominator. |
| Order items | Deduplicate by order and item sequence. Retain the latest typed price and freight. | `fact_order_items`. Sum delivered price and freight once per item. |
| Order payments | Preserve one row per order and payment sequence. | `fact_payments`. Use payment grain for tender mix and payment totals. |
| Order reviews | Preserve response IDs and scores. | `fact_reviews` for response-grain counts, with per-order averages in `fact_orders`. |
| Customers and sellers | Normalize city, state and postal prefixes without collapsing source IDs. | `dim_customers` and `dim_sellers`. Count people by the buyer key. |
| Products and category translations | Type keys and resolve the English label where available. | `dim_products`. Optional dbt category snapshots retain observed versions. |
| Geolocation | Deduplicate validated observations and flag invalid coordinates. | `dim_location` uses normalized postal prefix, city and state, with centroids from valid points. |

## Audit and retention

Each batch includes source filenames and SHA-256 fingerprints. Silver keeps the source batch and Bronze row number. `pipeline_ops.batch`, `attempt` and `record_issue` preserve publication state, failure stages and quality exceptions. A manifest records the table counts for each successful Gold export. The reconciler independently compares source aggregates with Gold. Use the [operations queries](operations.md#retry-or-backfill) and [cloud verification record](verification.md) for reproduction.

For a shared sandbox, use a **proposed** retention target of 7 days for raw and rejected stream payloads, 30 days for Bronze/Silver and replay inputs after validation, and 90 days for technical logs and release manifests. Keep approved public aggregate evidence with the tracked release. Agree on a longer retention period with the data owner if reproducibility or audit policy requires it. These periods are operational guidance. Local commands do not schedule deletions. Remove test databases, checkpoints and Compose data only after identifying the project and confirming that its artifacts have been saved.

Generate the two GitHub-readable artifacts without cloud credentials or a live database:

```sh
uv run --locked dbt parse --project-dir analytics --profiles-dir analytics \
  --vars '{"enable_product_history": true}'
uv run --locked python scripts/document_lineage.py analytics/target/manifest.json
```
