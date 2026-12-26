# Baseline audit and implementation plan

Baseline `be905d0` on `main`. Reviewed the loader, SQLite schemas and queries, pipeline tests and CI, the notebook and its exports, the workbook and screenshot, historical report, and repository history. The upstream Olist snapshot is downloaded separately under Olist's dataset terms.

| Baseline finding | Decision |
|---|---|
| `eeaea4d` removed raw review join multiplication by averaging reviews per order. Category and seller summaries give each reviewed order one vote and keep revenue from unreviewed orders. | Preserve those semantics, retain individual responses in a separate fact, and use distinct order sets for category and seller attribution. |
| `8eea0b8` made on-time delivery a calendar-date comparison. Missing dates produce an unknown result. | Preserve the comparison and publish the eligible denominator. Guard elapsed delivery against impossible chronology. |
| The item export repeats order payment totals and review averages. Payment buckets use combinations of methods and report item sales. A freight ranking used an item-count threshold where its label implied orders. | Separate order, item, payment and review grain. Label payment value and delivered item revenue independently. |
| The delivered item join excludes orders without items and hides other order statuses. The historical aggregates and Excel workbook predate corrections. | Model all valid source orders, disclose delivered-order definitions and reconcile Bronze-to-Gold with independent source calculations. |
| The SQLite loader is a repeatable full rebuild but lacks durable batches, a watermark, explicit backfills, quarantine, and a tested publishing boundary. | Replace the active SQLite entry point with immutable Parquet, Spark cleaning, transactional PostgreSQL upserts, and tested dbt releases. |
| Raw data is already excluded. The zero-byte Excel file is invalid. The full workbook, notebook, report and exports document the project's original state. | Keep historical artifacts and tests under `legacy/`; remove the empty workbook. Retain the original source acquisition path. |

1. Define source contracts and replay boundaries. Build Bronze landing and historical batch preparation.
2. Implement Spark validation, Silver upserts, operational history, and recovery. Verify late data and duplicate handling.
3. Build and reconcile the dbt dimensional model. Validate against both adversarial fixtures and the complete Olist snapshot.
4. Deliver Docker, scheduled Airflow, CI, Power BI semantic and report materials, and an Azure/Fabric deployment guide. Record what can be executed in this environment.
