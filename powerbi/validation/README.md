# Report verification

## KPI reconciliation

Recalculated from the full verified Olist Gold Parquet release using the order and item facts and decimal arithmetic. The Desktop DAX query is available in [full-snapshot.dax](full-snapshot.dax). It still needs to be run against the loaded Windows semantic model.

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

## Report and interaction checks

| Test | Result |
|---|---|
| Report JSON, visual bindings and TMDL | Passed offline against Microsoft PBIR schemas. All configured fields resolve to the TMDL model. Microsoft TOM deserialized 10 tables, 14 relationships and 31 measures. |
| Four main pages and two hidden detail pages | PBIR structure, page order, visibility, alignment bounds and visual definitions passed offline. Desktop loading and rendering remain pending. |
| Between date and dropdown state slicers | All four main pages have one visible visual per field and share the configured sync groups. Tab-to-tab propagation remains pending in Desktop. |
| Combined date and state filtering | Gold check passed. São Paulo in July 2018 contains 2,715 delivered orders and R$371,820.82 delivered revenue. Clearing the Gold test scope recovered the full-snapshot KPIs. Desktop filter gestures remain pending. |
| Top N | PBIR sorts and ranking expressions passed. Re-ranking the Gold facts under the São Paulo and July 2018 scope changed the three result sets. Desktop sorting and visual refresh remain pending. |
| Seller and product drill-through | Hidden pages bind their respective IDs, accept additional filter context, and declare Back actions. Right-click drill-through and Back behavior remain pending in Desktop. |
| Status interactions | Executive Overview status selection targets the all-orders card and leaves the other KPI and trend visuals free of the status click. PBIR wiring passed. Desktop behavior remains pending. |
| YoY and MoM | Complete-period Gold check passed. July 2018 delivered revenue was R$1,027,807.28, compared with R$566,299.08 in July 2017 and R$1,011,978.29 in June 2018. These imply 81.4955% YoY and 1.5642% MoM. Desktop DAX execution remains pending. |
| Review cohort grain | The rankings and drill-through cards bind the existing item cohort measures. Gold spot checks confirmed that grouping by distinct order yields different scores from averaging over repeated item rows. |
| Annualized customer revenue | The standalone card defaults to August 2017 through July 2018. The verified source has delivered orders in all 12 months. Desktop rendering and DAX execution remain pending. |
| Adopt into an existing report | A three-page test copy retained every original visual query and all semantic-model file bytes while adding the three pages. The separately authored Windows project requires its definitions to be transferred before a real merge. |
