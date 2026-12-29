# Olist business insights

## Executive summary

The corrected Gold warehouse reconciles **99,441 orders, 96,478 deliveries, 110,197 delivered line items and R$15,419,773.75 in delivered revenue**. Late deliveries are associated with substantially lower review scores. In the observed snapshot, repeat purchases were uncommon, and delivery reliability varied across states. Prioritize delivery promise accuracy and investigate repeat purchasing using fresh, consented data before committing to broad campaigns.

This is the current analysis. The original workbook remains available as [historical evidence](../legacy/README.md).

![Monthly delivered revenue, on-time delivery by state, buyer retention and mean review score by delivery timing](evidence/analysis/commerce-insights.png)

## Sales, products and sellers

- November 2017 led the January 2017–July 2018 comparison window at **R$1,153,364.20** in delivered revenue. July 2018 reached **R$1,027,807.28**, up **81.50%** from July 2017 and **1.56%** from June 2018. Early and late partial-coverage periods are excluded from this monthly comparison. The available history is short for estimating a stable recurring seasonal effect.
- **Health and beauty** led categories at **R$1,412,089.53**, followed by watches and gifts at **R$1,264,333.12** and bed, bath and table at **R$1,225,209.26**. Office furniture met the promise on **91.95%** of 1,254 eligible orders containing an office furniture item. Each order counts once per category and may belong to multiple categories.
- **2,970 sellers** contributed delivered revenue. The top seller accounted for **1.60%** and the top ten for **12.93%**. The aggregate ranking supports distributed seller monitoring. It does not identify which seller caused any individual delay in a multi-seller order.

## Customer behavior

Among cohorts with a full following calendar month, **389 of 81,001 buyers (0.48%)** made a delivered purchase in that month. **1,626 of 69,406 buyers (2.34%)** with at least 90 days of follow-up made a subsequent delivered purchase within 90 days. Cohorts use the first observed delivered order by the recurring buyer ID. The observation cutoff is July 31, 2018. A first observed order may belong to an existing customer, and the snapshot has no cross-marketplace purchase history.

## Delivery reliability and reviews

**89,936 of 96,470 eligible deliveries (93.23%)** met the promised calendar date. For states with at least 1,000 eligible deliveries:

| Customer state | Eligible orders | On time | Wilson 95% interval |
|---|---:|---:|---:|
| São Paulo | 40,494 | 95.51% | 95.30–95.70% |
| Rio de Janeiro | 12,350 | 87.89% | 87.31–88.46% |
| Ceará | 1,279 | 86.24% | 84.24–88.02% |

Among **95,824 eligible reviewed orders**, the mean order review was **4.29/5** on time and **2.27/5** when late. The unadjusted difference was **2.02 points** with a Welch 95% confidence interval of **1.98–2.06**, and Cohen’s d was **1.71**. The rank correlation between elapsed delivery days and review score was **−0.235**. After adjustment for state, purchase month and log order value, lateness was associated with a **1.95-point lower score** with a buyer-clustered 95% interval of **1.91–1.99 points lower**.

The sample excludes 646 eligible orders without the required review or model inputs. The unit is the order, using the mean of valid responses for that order. Welch’s nominal test treats orders as independent. The regression clusters errors by 92,747 buyers. The three p-values were below floating-point reporting precision. The score is bounded and ordinal, and the model does not capture carrier, distance, disruption, product experience or review-selection effects. These are associations.

## Recommendations and indicators

| Decision | Evidence | Monitor |
|---|---|---|
| Audit promised dates and delivery handoffs in Rio de Janeiro and Ceará. Test any revised promise logic with comparable orders. | Both states lag São Paulo on eligible deliveries. The review gap persists after adjustment for the observed covariates. | Eligible on-time rate, eligible volume, median delay, estimated-versus-actual days, review coverage and mean score. |
| Test a post-delivery retention intervention with a holdout group. | 90-day repeat was 2.34% among eligible buyers. New cohorts require full follow-up. | Mature-cohort repeat and time to second delivered order, with follow-up and group size. |
| Monitor high-volume categories alongside seller-level service metrics. | Health and beauty led revenue. Top-ten seller revenue share was 12.93%, while category reliability varied. | Delivered revenue, item count, distinct eligible orders, seller share and late rate by category and state. |
| Plan capacity around measured peaks and reassess with current data. | November 2017 was the largest observed month, and July grew from 2017 to 2018. | Monthly revenue and order volume, YoY on full months, and fulfillment backlog near peaks. |

## Reproduce the analysis

First publish Gold and export its manifest and Parquet tables using the [Gold exporter](azure-fabric.md#lakehouse-synchronization). From the repository root run:

```sh
uv run --locked --group analysis python -m olist_pipeline.analysis \
  "$OLIST_GOLD_EXPORT_DIR" --out /tmp/olist-insights
```

The module verifies the manifest row counts, uses order grain for review and reliability, uses distinct buyers for cohorts, and keeps monetary totals at delivered item grain. [Analysis program](../src/olist_pipeline/analysis.py) · [Aggregate results](evidence/analysis/metrics.json) · [Gold verification](verification.md)
