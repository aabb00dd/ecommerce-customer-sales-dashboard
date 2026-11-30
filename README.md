# E-Commerce Customer & Sales Analytics Dashboard

A SQLite and Python pipeline that turns Olist's Brazilian marketplace CSVs into delivered-order KPIs, an exploratory notebook and an Excel dashboard. It covers sales by month, region and category, plus payments, delivery and customer reviews.

![Archived Excel dashboard preview](dashboard/screenshots/ecommerce_dashboard_full_preview.png)

## Data and method

Obtain the nine CSVs from the [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) under the terms listed by Olist. The source covers 2016–2018. Store the files locally in `data/raw/`. The raw dataset is credited to Olist and follows its own terms. See [LICENSE.txt](LICENSE.txt) for project code.

```mermaid
flowchart LR
    CSV["Olist CSVs"] --> DB["SQLite tables and key checks"]
    DB --> Views["Item, category-order and seller-order views"]
    Views --> KPI["KPI and business queries"]
    Views --> Exports["Local CSV exports"]
    Exports --> EDA["Jupyter exploration"]
    Exports --> Excel["Excel dashboard"]
```

- The main view includes exactly one row per delivered order item. Item revenue is price plus freight, in Brazilian reais.
- Multiple reviews are averaged per order before joining. Category and seller summaries weight each reviewed order once within its category or seller and keep unreviewed orders in revenue totals.
- Payment totals repeat across items from the same order. Aggregate them at order grain. The payment-type breakdown groups combinations of methods and reports item revenue, which may differ from payment value.
- Deliveries on the estimated calendar date count as on time. Timeliness is unknown when either date is missing or invalid. The on-time rate uses orders with both dates.

## Rebuild locally

Requirements are Python 3.12 and [uv](https://docs.astral.sh/uv/). Run from the repository root:

```sh
uv sync --locked --no-dev
uv run --locked --no-dev python sql/01_create_database.py
uv run --locked --no-dev python sql/03_run_basic_checks.py
uv run --locked --no-dev python sql/05_run_dashboard_view.py
uv run --locked --no-dev python sql/08_export_dashboard_data.py
```

Run the [KPI queries](sql/06_kpi_queries.sql) and [business queries](sql/07_business_questions.sql) against `database/olist.db` in a SQLite client. The build validates join keys and replaces the local database only after all inputs load. The loader accepts `--raw-dir`; all commands accept `--database`. Exports default to `data/generated/` and accept `--output-dir`.

For the [exploratory notebook](notebooks/01_eda.ipynb), run `uv run --locked --group notebook jupyter lab notebooks/01_eda.ipynb`. It reads the new export when available and falls back to the archived export. Notebook summary exports go to `data/generated/eda/`.

## Historical dashboard evidence

The [Excel workbook](dashboard/ecommerce_customer_sales_dashboard_full.xlsx), screenshot and [insights report](reports/insights_report.md) are from the original analysis. They report approximately R$15.49 million in item revenue, 96,478 delivered orders and an average review score of 4.16. Rebuilt figures may differ because the revised pipeline corrects review joins, review weighting and the treatment of unknown delivery dates. Refresh the workbook from new CSVs in Excel to apply the revised method to its charts. The relationship between delivery time and review score is observational.

## Testing

```sh
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest --cov=sql --cov-report=term-missing
```

GitHub Actions runs Ruff and a deterministic SQLite integration suite. The fixture checks the CLI, join grain, review and payment aggregation, delivery denominators, exports and recovery from invalid inputs. It does not depend on the Olist download.
