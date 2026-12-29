# Olist commerce data platform

An end-to-end analytics platform for the Brazilian Olist marketplace. It answers how sales change over time, where customers return, which deliveries miss their estimate, and how product and seller performance relates to customer satisfaction.

The project takes nine source CSVs through incremental ingestion, data quality checks, a tested dimensional warehouse and a four-page Power BI report. The repository includes local and cloud reproduction steps.

```mermaid
flowchart LR
    Olist["Olist CSVs or dated inbox"] --> Bronze["Bronze / immutable Parquet"]
    Bronze --> Spark["PySpark quality checks"]
    Spark --> Silver["Silver / Parquet and PostgreSQL upserts"]
    Silver --> dbt["dbt / PostgreSQL models and tests"]
    Flexible["Azure Database for PostgreSQL Flexible Server"] -. managed database profile .-> dbt
    dbt --> Gold["Gold / PostgreSQL star schema"]
    Gold --> PBI["Power BI semantic model"]
    Gold --> Export["Versioned Gold Parquet release"]
    Export --> ADLS["Azure Data Lake Storage Gen2"]
    ADLS -. Lakehouse shortcut and notebook .-> Fabric["Microsoft Fabric / Delta Lakehouse"]
    Fabric -. SQL analytics endpoint .-> PBI
    Airflow["Airflow daily orchestration"] --> Bronze
    Silver --> Quality["Checkpoints, rejected rows and alerts"]
```

## Technology stack

| Layer | Technologies |
|---|---|
| Ingestion and transformation | Python, PySpark, Parquet |
| Warehouse and data quality | PostgreSQL, dbt, Azure Database for PostgreSQL Flexible Server for the managed database profile |
| Orchestration and packaging | Airflow, Docker Compose, GitHub Actions |
| Cloud infrastructure and storage | Bicep, Azure Virtual Machines, ADLS Gen2, Microsoft Entra managed identity |
| Lakehouse and reporting | Microsoft Fabric notebooks, Delta Lakehouse and SQL analytics endpoint, Power BI PBIP and TMDL |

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

## Power BI report

Explore executive results, customer behavior, delivery performance, and product and seller rankings in four report pages. Synchronized date and customer-state slicers scope the analysis. Product and seller drill-through pages show individual delivered items, monthly revenue, and distinct-order review measures.

The version-controlled PBIP uses enhanced PBIR pages and a TMDL semantic model over PostgreSQL Gold. The repository owner opened the project in Windows Power BI Desktop and approved the design. All nine benchmark KPIs matched an independent Gold check. The validation record lists the live interaction and DAX checks that still need to be run. [Power BI project](powerbi/Olist.pbip) · [Connect and reproduce](powerbi/README.md) · [Validation results](powerbi/validation/README.md)

![Executive Overview in Power BI Desktop showing delivered revenue, order counts, and monthly sales growth](powerbi/screenshots/executive-overview.png)

[Customer Analytics](powerbi/screenshots/customer-analytics.png) · [Logistics and Delivery](powerbi/screenshots/logistics-and-delivery.png) · [Product and Seller Performance](powerbi/screenshots/product-seller-performance.png)

## Azure and Fabric deployment

The [deployment guide](docs/azure-fabric.md) covers the Azure VM and managed PostgreSQL profiles, versioned Gold exports to ADLS Gen2, and the Fabric workflow for publishing those exports to a Delta Lakehouse. The on-demand Azure demo checks quota and estimated cost before deployment and verifies cleanup after it runs.

The project owner confirmed later Olist deployments with Azure Database for PostgreSQL Flexible Server and Microsoft Fabric, including successful Fabric pipeline runs and SQL queries. The record distinguishes that confirmation from the checked-in deployment options and archived VM receipts. [Managed cloud deployment record](docs/managed-cloud-results.md)

The archived Spain Central VM run processed 99,441 marketplace orders, reconciled R$15.42 million in delivered revenue, and verified ten Gold Parquet tables and an idempotent incremental replay. Each dbt build created 11 tables and passed 73 data tests. [Azure VM results, cost and evidence](docs/azure-demo-results.md)

## Tests

```sh
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -m 'not integration'
docker compose run --rm -e OLIST_INTEGRATION=1 pipeline pytest -m integration -q
```

The integration fixture tests partial and repeated batches, distinct item, payment and review grain, freshness precedence, late-arriving parents, failure recovery after the Silver commit, historical backfills and KPI reconciliation. GitHub Actions also parses dbt, validates Compose and builds the pipeline image. See the [commands for dbt documentation and operations](docs/operations.md).

## Engineering decisions and scope

The historical dataset fits a full, indexed Gold rebuild. The pipeline only parses and merges new Silver batches, then publishes dbt-tested Gold atomically. Imports remain consistent until the next successful publish. The replay simulates arrival timing using the Olist snapshot. Source update history, deletions, and current production commerce events are outside the available dataset. Managing a large upstream change feed would require explicit event versions and an incremental Gold strategy.

The [audit and implementation plan](docs/audit.md) records the baseline decisions. The [legacy folder](legacy/README.md) preserves the original exploration and Excel evidence. See [verified results and remaining steps](docs/verification.md) and [CV bullets](docs/cv.md).
