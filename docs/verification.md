# Verification record

Full-source verification used all nine CSVs downloaded from the original Olist Kaggle listing. The archive SHA-256 was `967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784`. No source archive or local data directory is tracked.

## Observed local results

- The pipeline landed and cleaned all nine files and published Gold to PostgreSQL 16. The first dbt run ran out of workspace disk during a concurrent image build. After space was restored, the pipeline resumed from the Silver checkpoint and published successfully.
- An incremental batch containing 100 existing source payment keys rebuilt Gold without changing row counts or KPIs. Repeating the same dated batch returned `skipped`. The updated dbt run passed 11 table builds and 73 data tests.
- The independent Python check matched all 14 published metrics to the original CSVs. The four facts contain 99,441 orders, 112,650 items, 103,886 payments and 99,224 review responses. Total payment value is R$16,008,872.12 across all statuses. Delivered revenue is R$15,419,773.75 across 110,197 items. The two values measure different events and scopes.
- The original export contains 110,197 distinct delivered item keys and 643 repeated item rows. The historical item sum was R$15,489,665.55. The corrected sum is R$69,891.80 lower. The count of delivered orders is 96,478 in both snapshots.
- Silver recorded 279,669 duplicate geolocation observations and 31 out-of-bounds observations. All business transaction keys resolved in the final full dataset. Timing logic counted 89,936 orders on time out of 96,470 eligible deliveries.
- The integration fixture passed with real Spark, PostgreSQL and dbt. It exercises duplicate payloads, invalid data, a late parent, concurrent-writer rejection, a simulated failure after Silver, retry, repeated-batch handling and stale backfill precedence.
- The four pytest tests passed locally. GitHub Actions also built the main pipeline image, started PostgreSQL through Compose, and ran the integration fixture inside the image. Airflow 3.1.8 imported the daily DAG without errors.
- dbt generated its HTML documentation and catalog. PostgreSQL columns matched the TMDL import fields. The Gold Parquet exporter emitted ten tables whose row counts matched the manifest.

## Cloud verification

The archived Azure VM run published the initial and replay batches, skipped the duplicate replay, matched all 14 reconciliation metrics against the local Gold release, and checked ten published table files and the release manifest in ADLS Gen2. Azure confirmed deletion of the temporary project resources. [Azure VM results](azure-demo-results.md) · [Worker receipt](cloud-evidence/final-run/worker-summary.json)

The project owner confirmed that Olist was deployed with Azure Database for PostgreSQL Flexible Server and Microsoft Fabric. Fabric pipeline runs and SQL queries succeeded according to that confirmation. The later deployments lack configuration and execution receipts for independent verification. [Managed cloud deployment record](managed-cloud-results.md)

The [cloud reproduction guide](azure-fabric.md) describes the checked-in managed PostgreSQL profile and the Fabric Lakehouse notebook, manifest count checks and SQL analytics verification script. The template configuration and the benchmark counts describe the repository implementation and archived VM run respectively.

## Remaining manual and environment steps

- The Power BI project is version controlled, and its design received a Windows desktop review. See the [report verification record](../powerbi/validation/README.md) for checks completed on the report and checks that require the loaded Desktop model.
- Live cloud report refresh, scheduled Fabric orchestration and the GitHub Actions OIDC deployment require separate verification.
- Integrate the optional alert webhook and Power BI gateway with your organization's credentials and service configuration.

## Local platform extension

| Area | Verification and scope |
|---|---|
| Batch regression | Rebuilt the full warehouse from the nine original files with local PostgreSQL 17.12. Published the historical snapshot and a 100-payment replay, then reran the identical replay and observed `skipped`. All 14 source-to-Gold metrics matched, including 99,441 total orders, 96,478 deliveries, 110,197 delivered items and R$15,419,773.75. Both dbt builds passed 73 data tests. The new seller index was present after publication. [Batch evidence](evidence/local-batch-verification.json) |
| Streaming | Kafka 4.1.1 and Spark 4.0.5 processed 198,882 saved messages across two simulated deliveries of the Olist snapshot. The isolated recheck retained one event per order and categorized the second 99,441 messages as duplicates. The local warehouse retained 99,441 canonical orders. The targeted integration fixture also covers recent and expired delayed events, conflicting and malformed payloads, and offsets recovered from a restarted consumer. [Full replay evidence](evidence/streaming-full-replay.json) · [Streaming guide](streaming.md) |
| SQL | `EXPLAIN (ANALYZE, BUFFERS)` showed a median of 0.081 ms with the index versus 0.570 ms under the existing indexes for the measured seller-month trend. The full ranking still used a sequential scan. [Benchmark and limitations](sql-performance.md) |
| History | The dbt workflow captured 32,951 current product observations and no matched versions for purchases preceding those observations. The isolated simulated-change fixture tests updates, unchanged records, new records, and half-open temporal joins. Gold publication succeeded after the snapshot. [Product history](product-history.md) |
| Governance | Parsed dbt with history enabled and generated the dictionary and Mermaid lineage for inspection in GitHub. [Lineage](lineage.md) · [Dictionary](data-dictionary.md) · [Access and retention](governance.md) |
| Analysis | Ran the statistics module against the verified Gold export. The generated totals match the four headline KPIs. [Current report](business-insights.md) · [Calculated metrics](evidence/analysis/metrics.json) |
| Power BI | Preserved the approved PBIP/TMDL and screenshots. Compared the nine headline KPIs and the July/SP reference values for all 31 measures against the Gold export. The queries, input parameters, expected app interactions and Windows-only items are in the report checklist. The scoped Gold reference checks the intended calculation. DAX execution, refresh and interactive verification require Power BI Desktop. [Report verification](../powerbi/validation/README.md) |

The full data checks used the isolated local PostgreSQL and Kafka processes because the workspace's Docker storage driver exhausted disk space. The Compose profiles are part of the CI matrix. Existing Azure and Fabric evidence remains in the archived deployment records.
