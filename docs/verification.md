# Verification record

Full-source verification used all nine CSVs downloaded from the original Olist Kaggle listing. The archive SHA-256 was `967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784`. No source archive or local data directory is tracked.

## Observed results

- The pipeline landed and cleaned all nine files and published Gold to PostgreSQL 16. The first dbt run ran out of workspace disk during a concurrent image build. After space was restored, the pipeline resumed from the Silver checkpoint and published successfully.
- An incremental batch containing 100 existing source payment keys rebuilt Gold without changing row counts or KPIs. Repeating the same dated batch returned `skipped`. The updated dbt run passed 11 table builds and 73 data tests.
- The independent Python check matched all 14 published metrics to the original CSVs. The four facts contain 99,441 orders, 112,650 items, 103,886 payments and 99,224 review responses. Total payment value is R$16,008,872.12 across all statuses. Delivered revenue is R$15,419,773.75 across 110,197 items. The two values measure different events and scopes.
- The original export contains 110,197 distinct delivered item keys and 643 repeated item rows. The historical item sum was R$15,489,665.55. The corrected sum is R$69,891.80 lower. The count of delivered orders is 96,478 in both snapshots.
- Silver recorded 279,669 duplicate geolocation observations and 31 out-of-bounds observations. All business transaction keys resolved in the final full dataset. Timing logic counted 89,936 orders on time out of 96,470 eligible deliveries.
- The integration fixture passed with real Spark, PostgreSQL and dbt. It exercises duplicate payloads, invalid data, a late parent, concurrent-writer rejection, a simulated failure after Silver, retry, repeated-batch handling and stale backfill precedence.
- The four pytest tests passed locally. GitHub Actions also built the main pipeline image, started PostgreSQL through Compose, and ran the integration fixture inside the image. Airflow 3.1.8 imported the daily DAG without errors.
- dbt generated its HTML documentation and catalog. PostgreSQL columns matched the TMDL import fields. The Fabric Parquet exporter emitted ten tables whose row counts matched the release manifest.

## Remaining manual and environment steps

- Assemble and render the four main Power BI pages and two drill-through pages in Power BI Desktop on Windows. The semantic model, DAX, theme and build specification are version controlled. Validate Desktop refresh, visual interactions and accessibility there.
- Deploy Azure and Fabric with an authorized Azure subscription, storage identity and Fabric workspace capacity. The checked-in storage template and Fabric notebook cover deployment and release consumption. Cloud-side credentials, scheduling and report refresh were not available during verification.
- Integrate the optional alert webhook and Power BI gateway with your organization's credentials and service configuration.
