# Olist Power BI report

The Olist report covers executive performance, customers, logistics, and product and seller rankings. Four main pages and two hidden drill-through pages are stored as enhanced PBIR alongside the TMDL semantic model and the Olist theme. The repository owner reviewed the report in Windows Power BI Desktop and approved the design. [Open the Power BI project](Olist.pbip)

## Screenshots

| Executive Overview | Customer Analytics |
|---|---|
| ![Executive Overview showing delivered revenue and growth](screenshots/executive-overview.png) | ![Customer Analytics showing retention, review scores, and delivery geography](screenshots/customer-analytics.png) |
| **Logistics and Delivery** | **Product and Seller Performance** |
| ![Logistics and Delivery showing timeliness and delivery performance](screenshots/logistics-and-delivery.png) | ![Product and Seller Performance showing category rankings and product and seller review scores](screenshots/product-seller-performance.png) |

These are captures from the approved report in Windows Power BI Desktop. [Full-size screenshots](screenshots/README.md)

## Connect and refresh

1. Publish the full Olist Gold release using the [repository instructions](../README.md). Open the project in a current Windows Power BI Desktop release that supports PBIP and enhanced PBIR.
2. In **Transform data → Edit parameters**, set `DbServer` to the server and port for your PostgreSQL instance. Use `localhost:5433` for the supplied local setup or `localhost:5432` for default Compose. Set `DbName` to `olist` and `GoldSchema` to `gold`, or supply your deployment's values.
3. In **Data source settings**, authenticate with a [read-only PostgreSQL reporting role](../docs/operations.md#read-only-reporting-role). Save credentials in Desktop's credential store. Refresh the model.
4. Verify `dim_date` is marked as a date table using `date_day`. Select **View → Sync slicers** to inspect the two visible groups. On the full snapshot, clear both slicers and run [full-snapshot.dax](validation/full-snapshot.dax) in **DAX query view** to compare against the [verification record](validation/README.md).

The report links to its local semantic model through the PBIR `byPath` reference. The model imports nine Gold tables and uses a separate measures table. Its 14 active, single-direction relationships connect date, customer and location dimensions to the four facts. Products and sellers filter item rows. The cohort measures then pass distinct order IDs to the order fact for satisfaction and delivery calculations.

## Pages and interactions

| Page | What it shows |
|---|---|
| Executive Overview | Delivered revenue, all orders, delivered orders, average order value, a monthly revenue trend, month-over-month and year-over-year growth, and order status. Selecting a status filters the all-orders card. |
| Customer Analytics | Delivered and returning customers, repeat purchase rate, order satisfaction, a response-score histogram, historical customer segments, geographic distribution and an annualized revenue estimate. |
| Logistics and Delivery | Average delivery duration, on-time and late rates, eligible orders, comparable promised and actual delivery days, seller and regional delivery metrics, and review scores by delivery timing. |
| Product and Seller Performance | Top 10 categories and Top 20 products and sellers, ranked by delivered revenue. The tables include line-item counts, average item price, and distinct-order review measures. |
| Seller Detail and Product Detail | Hidden drill-through pages with delivered revenue, items, average item price, cohort review score, and the selected seller's or product's monthly revenue and delivered item lines. |

Use the **Order date** Between slicer and the **Customer state** dropdown on any main page. Clear them to restore the full snapshot for the main KPIs. For growth comparisons, use complete months in the January–July 2018 comparison window. The projected 12-month revenue card uses August 2017 through July 2018 before additional slicer filters. It annualizes observed revenue per customer, so short or partial selections can change its interpretation. Revenue includes freight. Low-scoring orders have an average review score of two or below.

On Product and Seller Performance, select a category to narrow both tables. Right-click a product or seller ID and choose **Drill through** to the corresponding detail page. The detail page keeps the current filters. Use the Back button to return. In Desktop edit mode, use Ctrl+click for the Back action.

## Business results

The full Gold snapshot records R$15,419,773.75 in delivered revenue across 96,478 delivered orders. Average order value was R$159.83, and 93.23% of eligible deliveries arrived on time. São Paulo led delivered revenue at R$5.77 million. Health and beauty led categories at R$1.41 million. [Full KPI reconciliation](validation/README.md)

## Verification

Run the checks from the repository root. The schema check reads Microsoft's published JSON schemas. Publish the full Olist Gold release first, and point both data checks to its Parquet export folder.

```sh
uv run --locked python powerbi/validation/check_pbir.py powerbi/Olist.pbip --schemas
uv run --locked python powerbi/validation/reconcile_export.py "$OLIST_GOLD_EXPORT_DIR"
uv run --locked python powerbi/validation/check_gold_interactions.py "$OLIST_GOLD_EXPORT_DIR"
```

The data checks use the Parquet release produced by the [Gold exporter](../docs/azure-fabric.md#lakehouse-synchronization). The verification record separates the owner’s visual approval, the direct PBIR and Gold checks, and the tests that require the loaded Desktop model. Fabric SQL analytics is an alternate source for a copy of the report. The checked-in PBIP currently imports PostgreSQL Gold. [Verification results](validation/README.md) · [Azure and Fabric guide](../docs/azure-fabric.md)
