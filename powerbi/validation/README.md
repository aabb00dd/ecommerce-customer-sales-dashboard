# Report verification

## KPI reconciliation

All nine benchmarks were recomputed directly from the verified full Olist Gold Parquet release using the order and item facts and decimal arithmetic. The comparison uses the documented precision for each benchmark. Execution of [full-snapshot.dax](full-snapshot.dax) against the loaded Windows model remains unverified.

| KPI | Recalculated | Expected display | Result |
|---|---:|---:|---|
| Delivered revenue | R$15,419,773.750000 | R$15,419,773.75 | Pass |
| Total orders | 99,441 | 99,441 | Pass |
| Delivered orders | 96,478 | 96,478 | Pass |
| Average order value | R$159.8268387612 | R$159.83 | Pass |
| On-time delivery rate | 93.2269099202% | 93.23% | Pass |
| Timeliness eligible orders | 96,470 | 96,470 | Pass |
| Delivered items | 110,197 | 110,197 | Pass |
| Average delivery duration | 12.5582171064 days | 12.56 days | Pass |
| Average reviewed-order score | 4.1561865208 | 4.1562 | Pass |

## Windows visual review

The repository owner opened the project in Windows Power BI Desktop, approved the design, and supplied captures of all four main pages and both detail pages. The [four published captures](../screenshots/README.md) show the default report scope. Those captures display R$15.42 million delivered revenue, R$159.83 average order value, 96,470 eligible deliveries, 93.2% on-time delivery, 12.56 average delivery days, and a 4.16 review score, consistent with Gold at the displayed precision. Order and item count cards use compact display units.

## Report and interaction checks

| Test | Direct verification | Desktop status |
|---|---|---|
| PBIR and TMDL | Passed for all 56 visual definitions. Microsoft PBIR schemas validated the report, the binding check resolved configured fields, and Microsoft TOM deserialized 10 tables, 14 relationships, and 31 measures. | Owner confirmed the report opened in Desktop. |
| Pages, visual bounds, and screenshots | Four main pages and two hidden detail pages were present. Every visible visual fit within its canvas, and the bounds did not overlap. The four published PNGs matched the uploaded files byte for byte. | Owner approved the design. The supplied captures show all four main pages and both detail pages rendered. |
| Date and state slicers | All four main pages had one visible date range and one visible state dropdown with the corresponding sync group. Both slicers targeted the analytical visuals on each page. | Synchronization and clearing filters are unverified in Desktop. |
| Combined filters | São Paulo in July 2018 returned 2,715 delivered orders and R$371,820.82 delivered revenue in the Gold facts. | Combined date and state selections are unverified in Desktop. |
| Top N | PBIR uses delivered revenue for the category, product and seller ranks. July 2018 in São Paulo replaced 1 category, 19 products, and 13 sellers in their respective Top N lists. | Rankings after a slicer change are unverified in Desktop. |
| Product and seller drill-through | Hidden pages bound the respective IDs and included the review-cohort measure, kept additional filter context, and declared Back actions. | Both detail captures show the pages and Back buttons at the full-snapshot scope. Right-click navigation, the selected ID filter, and both Back actions remain unverified. |
| Order status | The Executive Overview status chart targets the All Orders card. Its selection leaves the other KPI and trend visuals free of the status click. | Order status selection is unverified in Desktop. |
| YoY and MoM | The monthly growth chart defaults to January–July 2018. July 2018 delivered revenue of R$1,027,807.28 compared with R$566,299.08 in July 2017 and R$1,011,978.29 in June 2018. These complete periods yield 81.4955% YoY and 1.5642% MoM. | Execution of the period measures against the loaded model remains unverified. |
| Item cohorts | The product example had 194 item rows across 186 distinct orders, with a 4.2258 review score and 18 low-scoring orders. The seller example had 1,148 item rows across 1,124 distinct orders, with a 4.1505 review score and 146 low-scoring orders. Both distinct-order averages differ from their item-weighted averages. | The performance capture matches both review scores at the reported precision of 4.23 and 4.15, and matches both low-scoring order counts. Results after changing a slicer remain unverified. |
| Annualized customer revenue | The card defaults to August 2017–July 2018. Recalculating the full 12-month scope gave R$165.0235886602 per delivered customer. | The customer capture shows the expected R$165.02. Results after changing a slicer remain unverified. |

## Repeatable checks for all measures

The [scoped DAX query](scoped-measures.dax) exercises all 31 declared measures under July 2018 and customer state SP. [Expected values](scoped-expected.json) were independently calculated from the verified Gold Parquet release. These are Gold-side oracles. Only a Desktop run of the query can validate DAX execution.

```sh
uv run --locked --group analysis python powerbi/validation/measure_reference.py \
  "$OLIST_GOLD_EXPORT_DIR" --out /tmp/olist-scoped-expected.json
uv run --locked python powerbi/validation/measure_reference.py
```

## Windows Desktop checklist

Use a copy of the PBIP. Connect it to the full Gold warehouse using the [report connection parameters](../README.md#connect-and-refresh). In Power BI Desktop use **Home → Refresh**, supply local read-only database credentials if prompted, wait for the import to finish, and confirm the four report pages render without relationship or query errors. Run both `full-snapshot.dax` and `scoped-measures.dax` in DAX Query View. Compare the nine full KPIs and all 31 scoped values, allowing the card display precision for presentation. For numeric query comparisons use an absolute tolerance of 0.0001 for decimal and ratio results. Record the Desktop version, data release and observed outputs before marking a check passed.

| Action in Desktop | Expected check |
|---|---|
| Set Order date to July 1–31, 2018 and Customer state to SP on Executive Overview. Switch to each main page and return. Clear the state on Customer Analytics and return to Executive Overview. | Both selections follow the synchronized slicers. The combined scope gives 2,715 delivered orders and R$371,820.82. Clearing state restores national July results on every page. |
| Apply July and SP on Product and Seller Performance. Clear both filters and compare the tables. | The scoped visual replaces 1 category, 19 products and 13 sellers relative to the full Top N lists. Compare the top IDs against the generated reference below. |
| Right-click the scoped top product and use **Drill through → Product Detail**. Return with the Back button. Repeat on the scoped top seller. | Each page retains July and SP, lists only the selected ID, and the Back button restores the originating scope. Use Ctrl+click in Desktop edit mode. |
| Select a category on Product and Seller Performance, inspect the product and seller visuals, then clear the selection. | Both tables narrow to the selected category and then restore their overall scope. |
| With the slicers cleared, select canceled on the Executive Overview order-status chart and compare the All Orders card and delivered metrics. | All Orders shows 625. Delivered Revenue stays at R$15,419,773.75, and period trends retain their baseline values. |
| Compare the July 2018 national growth values and July/SP values from DAX Query View. | National July returns 81.4955% YoY and 1.5642% MoM. The prior period totals and growth for SP match the scoped oracle. |
| Compare customer and seller results with July/SP selected. Run the scoped query, clear SP for national scope, and check a seller detail ID. | Delivered Customers, Returning Customers and Repeat Purchase Rate match the scoped oracle. Seller review and eligibility metrics use distinct orders in the selected seller cohort. |

Generate the exact Top N rank replacements and the full scoped product and seller IDs with `uv run --locked python powerbi/validation/check_gold_interactions.py "$OLIST_GOLD_EXPORT_DIR"`. Use the reported distinct-order review measures for the drill-through check.
