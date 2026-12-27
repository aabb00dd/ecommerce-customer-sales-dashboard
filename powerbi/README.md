# Olist Power BI report

Open [Olist.pbip](Olist.pbip) in Power BI Desktop on Windows. The project includes four main report pages and two hidden detail pages in enhanced PBIR, a TMDL semantic model, and the Olist theme. The first three pages in this checkout are standalone implementations based on the repository's report specification. The separately authored Desktop report could not be transferred because its archives exceeded the workspace upload limit. The adoption command below can combine the new pages with that report while retaining its existing visuals, connections and semantic model.

## Connect and refresh

1. Publish the full Olist Gold release using the [repository instructions](../README.md). Open the project in a current Windows Power BI Desktop release that supports PBIP and enhanced PBIR.
2. In **Transform data → Edit parameters**, set `DbServer` to the server and port for your PostgreSQL instance. Use `localhost:5433` for the supplied local setup or `localhost:5432` for default Compose. Set `DbName` to `olist` and `GoldSchema` to `gold`, or supply your deployment's values.
3. In **Data source settings**, authenticate with the read-only PostgreSQL reporting role. Save credentials in Desktop's credential store. Refresh the model.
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

## Add the pages to an existing Desktop project

Close Desktop and point the adoption command at the local project containing the three existing pages. Select a new output directory outside that project. The command copies the native report metadata and semantic model, keeps the existing visual queries, adds the three new pages, and places or reuses the synchronized slicers.

```powershell
python powerbi/adopt_report_pages.py "C:\Reports\Existing\Olist.pbip" --output "C:\Reports\Combined"
```

Open the new copy and review the adjusted positions. Any mixed-measure visual that requires a choice about its default date period is reported by the command. Confirm Desktop interactions and capture the four main pages in [screenshots](screenshots/README.md).

## Verification

Run the offline checks from the repository root. The optional schema check reads Microsoft's published JSON schemas.

```sh
uv run --locked python powerbi/validation/check_pbir.py powerbi/Olist.pbip --schemas
uv run --locked python powerbi/validation/reconcile_export.py data/lake/exports/<release-id>
```

The [verification record](validation/README.md) contains the numeric results and distinguishes data and PBIR checks from tests requiring Desktop. The report can also use Fabric Gold by replacing the PostgreSQL import source in Power Query with the Fabric SQL analytics endpoint. [Azure and Fabric guide](../docs/azure-fabric.md)
