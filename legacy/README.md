# Historical SQLite and Excel analysis

This folder preserves the original SQLite queries, CSV exports, exploratory notebook and Excel report for provenance. Use the [current platform](../README.md) to reproduce corrected business KPIs.

The original workbook and reports cover delivered-order sales, payments, delivery and reviews. The archived export contains rows repeated by the historical review join. Read the [reconciliation](../docs/verification.md) before citing any numbers from the historical materials.

- [Excel workbook](dashboard/ecommerce_customer_sales_dashboard_full.xlsx)
- [Dashboard preview](dashboard/screenshots/ecommerce_dashboard_full_preview.png)
- [Exploratory notebook](notebooks/01_eda.ipynb)
- [Historical report](reports/insights_report.md)

To run the old pipeline from the repository root with the original CSVs in `data/raw`:

```sh
uv sync --locked --group legacy
uv run --locked --group legacy python legacy/sql/01_create_database.py --raw-dir data/raw
uv run --locked --group legacy python legacy/sql/03_run_basic_checks.py
uv run --locked --group legacy python legacy/sql/05_run_dashboard_view.py
uv run --locked --group legacy python legacy/sql/08_export_dashboard_data.py --output-dir data/generated
uv run --locked --group legacy pytest legacy/tests
```

The notebook reads `data/generated/olist_dashboard_data.csv` when available and otherwise uses the historical export. Start JupyterLab with `uv run --locked --group legacy jupyter lab legacy/notebooks/01_eda.ipynb`.
