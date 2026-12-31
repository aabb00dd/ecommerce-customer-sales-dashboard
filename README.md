# Olist commerce data platform

An end-to-end analytics platform for the Brazilian Olist marketplace. It answers how sales change over time, where customers return, which deliveries miss their estimate, and how product and seller performance relates to customer satisfaction.

The project takes nine source CSVs through incremental ingestion, data quality checks, a tested dimensional warehouse and a four-page Power BI report. The repository includes local and cloud reproduction steps.

```mermaid
flowchart LR
    Olist["Olist CSVs or dated inbox"] --> Bronze["Bronze / immutable Parquet"]
    Olist -. historical orders .-> Kafka["Optional simulated replay / Kafka KRaft"]
    Kafka --> Stream["Spark Structured Streaming / separate medallion path"]
    Bronze --> Spark["PySpark quality checks"]
    Spark --> Silver["Silver / Parquet and PostgreSQL upserts"]
    Silver --> dbt["dbt / PostgreSQL models and tests"]
    Flexible["Azure Database for PostgreSQL Flexible Server"] -. managed database profile .-> dbt
    dbt --> Gold["Gold / PostgreSQL star schema"]
    Gold --> PBI["Power BI semantic model"]
    Gold -. observed category versions .-> History["dbt SCD Type 2 snapshot and temporal item model"]
    Gold --> Export["Versioned Gold Parquet release"]
    Export --> Statistics["Reproducible business analysis"]
    Export --> ADLS["Azure Data Lake Storage Gen2"]
    ADLS -. Lakehouse shortcut and notebook .-> Fabric["Microsoft Fabric / Delta Lakehouse"]
    Fabric -. SQL analytics endpoint .-> PBI
    Airflow["Airflow daily orchestration"] --> Bronze
    Silver --> Quality["Checkpoints, rejected rows and alerts"]
```

## Technology stack

| Layer | Technologies |
|---|---|
| Ingestion and transformation | Python, PySpark, Parquet, Kafka KRaft and Spark Structured Streaming |
| Warehouse and data quality | PostgreSQL, dbt models, data tests and SCD Type 2 snapshots, Azure Database for PostgreSQL Flexible Server for the managed database profile |
| Orchestration and packaging | Airflow, Docker Compose, GitHub Actions |
| Cloud infrastructure and storage | Bicep, Azure Virtual Machines, ADLS Gen2, Microsoft Entra managed identity |
| Lakehouse and reporting | Microsoft Fabric notebooks, Delta Lakehouse and SQL analytics endpoint, Power BI PBIP and TMDL |
| Statistical analysis | pandas, NumPy, SciPy, statsmodels and Matplotlib |

The [verification record](docs/verification.md) identifies which paths were exercised and what the evidence covers.

## Run locally

Requirements are Docker with Compose v2 and the nine CSVs from the [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). The upstream dataset covers 2016–2018 and has its own terms. Keep the CSVs in `data/raw/`. The project code is [MIT licensed](LICENSE.txt).

```sh
mkdir -p data/raw
cp .env.example .env
# Set POSTGRES_PASSWORD in .env before starting
docker compose up -d --wait postgres
docker compose build pipeline
docker compose run --rm pipeline python -m olist_pipeline.cli run --batch 2018-10-30
docker compose run --rm pipeline python -m olist_pipeline.reconcile
```

The reconciliation reruns independent CSV calculations and compares the totals with Gold. Use a PostgreSQL client on `localhost:5432`, with the user, database and password in `.env`. Inspect the release in `gold.kpi_reconciliation` and the run history in `pipeline_ops.batch`. If your Linux UID or GID differs from 1000, set `OLIST_UID` and `OLIST_GID` in `.env` for the pipeline's bind mounts.

For a new replay, follow the [incremental and Airflow instructions](docs/operations.md). Scheduled work consumes ready folders. The pipeline can also accept a manual batch, retry a checkpoint or take an older backfill. The [architecture and dimensional model](docs/architecture.md) define every table's grain, relationships, quality rules and release behavior.

## Optional streaming and product history

The [Kafka streaming guide](docs/streaming.md) starts a local KRaft broker and replays the historical orders CSV. Spark persists Bronze offsets, deduplicates Silver order events, routes invalid and late events to a dead-letter topic, and aggregates the simulation in its own Gold view. The batch Gold tables remain the Power BI source.

The [product history guide](docs/product-history.md) captures category versions with a dbt snapshot and shows how to join an item to an observed version at purchase time. Run it after publishing Gold with `docker compose run --rm pipeline python -m olist_pipeline.history`.

The [data dictionary](docs/data-dictionary.md), [generated dbt lineage](docs/lineage.md) and [governance guide](docs/governance.md) describe field meanings, access, retention and source traceability.

## SQL performance

The covering partial index for delivered sellers cut median execution time for the measured seller-month trend from 0.570 ms to 0.081 ms. The full seller ranking still used a sequential scan. [Benchmark method and plans](docs/sql-performance.md)

## Verified business results

| KPI | Full Olist snapshot |
|---|---:|
| Total orders | 99,441 |
| Delivered orders | 96,478 |
| Delivered line items | 110,197 |
| Delivered revenue, including freight | R$15,419,773.75 |
| Average delivered order value | R$159.83 |
| On-time delivery | 93.23% of 96,470 eligible deliveries |
| Average delivery duration | 12.56 days |
| Average reviewed-order score | 4.1562 out of 5 |

São Paulo led delivered revenue at R$5.77 million, and health and beauty led product categories at R$1.41 million. November 2017 was the highest-revenue month at R$1.15 million. Reviewed on-time orders averaged 4.29 out of 5, compared with 2.27 for reviewed late orders. The difference is observational. The [verification record](docs/verification.md) explains the reconciliation and the adjustment from the archived workbook.

The [current business insights report](docs/business-insights.md) includes cohort retention, revenue trends, delivery confidence intervals, review-score effect sizes and an adjusted regression. It links the measured results to operational recommendations and includes the code and charts.

## Power BI report

Explore executive results, customer behavior, delivery performance, and product and seller rankings in four report pages. Synchronized date and customer-state slicers scope the analysis. Product and seller drill-through pages show individual delivered items, monthly revenue, and distinct-order review measures.

The version-controlled PBIP uses enhanced PBIR pages and a TMDL semantic model over PostgreSQL Gold. The repository owner opened the project in Windows Power BI Desktop and approved the design. The nine benchmark KPIs matched a Gold check. The validation record includes a query that covers all 31 declared DAX measures, expected values under date and state filters, and the remaining Windows interaction and refresh checks. [Power BI project](powerbi/Olist.pbip) · [Connect and reproduce](powerbi/README.md) · [Validation results](powerbi/validation/README.md)

![Executive Overview in Power BI Desktop showing delivered revenue, order counts, and monthly sales growth](powerbi/screenshots/executive-overview.png)

[Customer Analytics](powerbi/screenshots/customer-analytics.png) · [Logistics and Delivery](powerbi/screenshots/logistics-and-delivery.png) · [Product and Seller Performance](powerbi/screenshots/product-seller-performance.png)

## Azure and Fabric deployment

The [deployment guide](docs/azure-fabric.md) covers the Azure VM and managed PostgreSQL profiles, versioned Gold exports to ADLS Gen2, and the Fabric workflow for publishing those exports to a Delta Lakehouse. The on-demand Azure demo checks quota and estimated cost before deployment and verifies cleanup after it runs.

The project owner confirmed later Olist deployments with Azure Database for PostgreSQL Flexible Server and Microsoft Fabric, including successful Fabric pipeline runs and SQL queries. The record distinguishes that confirmation from the checked-in deployment options and archived VM receipts. [Managed cloud deployment record](docs/managed-cloud-results.md)

The archived Spain Central VM run processed 99,441 marketplace orders, reconciled R$15.42 million in delivered revenue, and verified ten Gold Parquet tables and an idempotent incremental replay. Each dbt build created 11 tables and passed 73 data tests. [Azure VM results, cost and evidence](docs/azure-demo-results.md)

## Tests

```sh
uv sync --locked --group analysis
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked --group analysis pytest -m 'not integration and not streaming'
docker compose run --rm -e OLIST_INTEGRATION=1 pipeline pytest -m integration -q
docker compose --profile streaming run --rm -e OLIST_STREAMING_INTEGRATION=1 \
  streaming pytest -m streaming -q
```

The integration tests exercise batch publication and retries, product history changes and temporal joins, and Kafka offset recovery with duplicates and late or invalid inputs. GitHub Actions also checks documentation, dbt lineage, statistical helpers, Power BI definitions and Compose, then imports the Airflow DAG. See the [verification record](docs/verification.md) for the observed results.

## Engineering decisions and scope

The historical dataset fits a full, indexed Gold rebuild. The pipeline only parses and merges new Silver batches, then publishes dbt-tested Gold atomically. Imports remain consistent until the next successful publish. The replay simulates arrival timing using the Olist snapshot. Source update history, deletions, and current production commerce events are outside the available dataset. Managing a large upstream change feed would require explicit event versions and an incremental Gold strategy.

The [audit and implementation plan](docs/audit.md) records the baseline decisions. The [legacy folder](legacy/README.md) preserves the original exploration and Excel evidence. See [verified results and remaining steps](docs/verification.md) and [CV bullets](docs/cv.md).

## Known limitations

- The public Olist data represents a fixed 2016–2018 snapshot. Historical replay simulates arrival timing; it is not a live commerce feed and cannot establish upstream edits or deletions.
- The batch warehouse rebuilds Gold at the scale of this snapshot. A substantially larger or frequently changing source needs an explicit change feed and incremental Gold strategy.
- Cloud deployments, Fabric synchronization, and Power BI refresh depend on separately configured Azure/Fabric tenants, credentials, capacity, and client tooling. Live refresh, scheduled Fabric orchestration, and GitHub Actions OIDC deployment still require environment-specific verification.
- Power BI DAX execution and interactive refresh checks require Power BI Desktop on Windows; the repository's validation record distinguishes checked-in reference calculations from those manual checks.

See the [verification record](docs/verification.md) for evidence scope and the [deployment guide](docs/azure-fabric.md) for required cloud configuration.

## License

Project source code is licensed under the [MIT License](LICENSE.txt). The Olist dataset is separately provided by its publisher and remains subject to its own terms.
