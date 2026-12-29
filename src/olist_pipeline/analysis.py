"""Produce reproducible business statistics from an immutable Gold export."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402
from scipy import stats  # noqa: E402
from statsmodels.stats.proportion import proportion_confint  # noqa: E402

FIRST_COMPLETE = pd.Period("2017-01", "M")
LAST_COMPLETE = pd.Period("2018-07", "M")


def read_table(release, manifest, table, columns):
    file = release / f"{table}.parquet"
    if pq.read_metadata(file).num_rows != manifest["tables"][table]:
        raise ValueError(f"{table} row count does not match the release manifest")
    return pd.read_parquet(file, columns=columns)


def p_value(value):
    # Extremely small probabilities underflow in double precision.
    return float(value) if value > 0 else "<1e-300"


def welch_effect(on_time, late):
    test = stats.ttest_ind(on_time, late, equal_var=False)
    ci = test.confidence_interval()
    pooled = np.sqrt(
        ((len(on_time) - 1) * on_time.var(ddof=1) + (len(late) - 1) * late.var(ddof=1))
        / (len(on_time) + len(late) - 2)
    )
    return {
        "on_time_n": len(on_time),
        "late_n": len(late),
        "on_time_mean": on_time.mean(),
        "late_mean": late.mean(),
        "on_time_minus_late": on_time.mean() - late.mean(),
        "difference_ci95": [ci.low, ci.high],
        "welch_p": p_value(test.pvalue),
        "cohen_d": (on_time.mean() - late.mean()) / pooled,
    }


def retention(orders, end_month=LAST_COMPLETE):
    end = end_month.end_time
    purchases = orders.loc[
        orders["date"] <= end, ["buyer", "date", "order_id"]
    ].sort_values(["buyer", "date", "order_id"])
    first = purchases.groupby("buyer")["date"].transform("min")
    cohort = first.dt.to_period("M")
    months = (
        (purchases["date"].dt.year - first.dt.year) * 12
        + purchases["date"].dt.month
        - first.dt.month
    )
    activity = purchases.assign(cohort=cohort, months=months).drop_duplicates(
        ["buyer", "months"]
    )
    matrix = (
        activity.groupby(["cohort", "months"])["buyer"].nunique().unstack(fill_value=0)
    )
    matrix = matrix.loc[matrix.index >= FIRST_COMPLETE].reindex(
        columns=range(7), fill_value=0
    )
    exposure = matrix.index.asi8[:, None] + np.arange(7) <= end_month.ordinal
    rates = matrix.div(matrix[0], axis=0).where(exposure)
    eligible_next = exposure[:, 1]
    mature = purchases.loc[first <= end - pd.Timedelta(days=90)]
    first_mature = first.loc[mature.index]
    repeat = mature.loc[
        (mature["date"] - first_mature).le(pd.Timedelta(days=90))
        & mature.groupby("buyer").cumcount().gt(0),
        "buyer",
    ].nunique()
    denominator = mature["buyer"].nunique()
    next_buyers = int(matrix.loc[eligible_next, 1].sum())
    next_size = int(matrix.loc[eligible_next, 0].sum())
    return {
        "m1_repeat_buyers": next_buyers,
        "m1_eligible_buyers": next_size,
        "m1_rate": next_buyers / next_size if next_size else None,
        "repeat_90d_buyers": repeat,
        "repeat_90d_eligible_buyers": denominator,
        "repeat_90d_rate": repeat / denominator if denominator else None,
    }, rates


def analyze(release):
    manifest = json.loads((release / "_READY.json").read_text())
    if manifest["release"] != release.name:
        raise ValueError("The manifest release ID must match its directory")
    orders = read_table(
        release,
        manifest,
        "fact_orders",
        [
            "order_id",
            "order_status",
            "customer_key",
            "location_key",
            "order_purchase_timestamp",
            "item_total",
            "delivered_on_time",
            "order_review_score",
            "delivery_days",
        ],
    )
    items = read_table(
        release,
        manifest,
        "fact_order_items",
        [
            "order_id",
            "order_status",
            "item_revenue",
            "product_key",
            "seller_key",
        ],
    )
    products = read_table(
        release, manifest, "dim_products", ["product_key", "product_category"]
    )
    geography = read_table(release, manifest, "dim_location", ["location_key", "state"])
    buyers = read_table(
        release, manifest, "dim_customers", ["customer_key", "customer_unique_id"]
    )
    delivered = (
        orders.loc[orders["order_status"] == "delivered"]
        .merge(geography, on="location_key", how="left", validate="many_to_one")
        .merge(buyers, on="customer_key", how="left", validate="many_to_one")
        .rename(
            columns={"customer_unique_id": "buyer", "order_purchase_timestamp": "date"}
        )
    )
    sold = items.loc[items["order_status"] == "delivered"].copy()
    if delivered["date"].isna().any() or delivered["buyer"].isna().any():
        raise ValueError("Delivered orders must have a purchase timestamp and buyer")
    delivered["date"] = pd.to_datetime(delivered["date"])
    delivered["month"] = delivered["date"].dt.to_period("M")
    delivered["item_total"] = delivered["item_total"].astype(float)

    monthly = (
        delivered.groupby("month")["item_total"]
        .sum()
        .reindex(pd.period_range(FIRST_COMPLETE, LAST_COMPLETE, freq="M"), fill_value=0)
    )
    eligible = delivered.loc[delivered["delivered_on_time"].notna()].copy()
    reviews = eligible.dropna(
        subset=["order_review_score", "delivery_days", "state", "buyer"]
    ).copy()
    reviews["score"] = reviews["order_review_score"].astype(float)
    reviews["late"] = (~reviews["delivered_on_time"].astype(bool)).astype(int)
    reviews["period"] = reviews["month"].astype(str)
    reviews["log_value"] = np.log1p(reviews["item_total"])
    effect = welch_effect(
        reviews.loc[reviews["late"] == 0, "score"],
        reviews.loc[reviews["late"] == 1, "score"],
    )
    correlation = stats.spearmanr(
        reviews["delivery_days"].astype(float), reviews["score"]
    )
    fit = smf.ols("score ~ late + log_value + C(state) + C(period)", data=reviews).fit(
        cov_type="cluster", cov_kwds={"groups": reviews["buyer"]}
    )
    retention_result, cohort_rates = retention(delivered)
    regions = []
    for state, group in eligible.groupby("state", dropna=False):
        n = len(group)
        if n < 1000 or pd.isna(state):
            continue
        on_time = int(group["delivered_on_time"].sum())
        low, high = proportion_confint(on_time, n, method="wilson")
        regions.append(
            {"state": state, "eligible": n, "on_time": on_time / n, "ci95": [low, high]}
        )
    regions.sort(key=lambda row: row["on_time"])
    sold = sold.merge(products, how="left", on="product_key", validate="many_to_one")
    # Keep money exact for published totals and product/seller rankings.
    categories = (
        sold.groupby("product_category", dropna=False)["item_revenue"]
        .sum()
        .sort_values(ascending=False)
    )
    sellers = (
        sold.groupby("seller_key")["item_revenue"].sum().sort_values(ascending=False)
    )
    category_region = eligible[["order_id", "delivered_on_time"]].merge(
        sold[["order_id", "product_category"]].drop_duplicates(),
        on="order_id",
        validate="one_to_many",
    )
    category_reliability = (
        category_region.groupby("product_category")["delivered_on_time"]
        .agg(["count", "mean"])
        .query("count >= 1000")
        .sort_values("mean")
    )
    total = sold["item_revenue"].sum()
    summary = {
        "release": manifest["release"],
        "kpis": {
            "total_orders": len(orders),
            "delivered_orders": len(delivered),
            "delivered_items": len(sold),
            "delivered_revenue_brl": str(total),
            "eligible_deliveries": len(eligible),
            "on_time_rate": float(eligible["delivered_on_time"].mean()),
        },
        "reviews": {
            **effect,
            "reviewed_eligible_orders": len(reviews),
            "excluded_eligible_orders": len(eligible) - len(reviews),
            "spearman_delivery_days_vs_score": correlation.statistic,
            "spearman_p": p_value(correlation.pvalue),
            "adjusted_late_score_difference": fit.params["late"],
            "adjusted_ci95": fit.conf_int().loc["late"].tolist(),
            "adjusted_p": p_value(fit.pvalues["late"]),
            "buyer_clusters": reviews["buyer"].nunique(),
            "adjusted_r_squared": fit.rsquared,
        },
        "retention": retention_result,
        "regional_reliability": regions,
        "top_categories": [
            {"category": name, "revenue_brl": str(value)}
            for name, value in categories.head(5).items()
        ],
        "category_reliability": [
            {
                "category": name,
                "eligible_orders": int(row["count"]),
                "on_time": row["mean"],
            }
            for name, row in category_reliability.iterrows()
        ],
        "seller_concentration": {
            "seller_count": len(sellers),
            "top_seller_share": float(sellers.head(1).sum() / total),
            "top_ten_share": float(sellers.head(10).sum() / total),
        },
        "monthly_delivered_revenue_brl": {
            str(month): round(value, 2) for month, value in monthly.items()
        },
        "peak_month": str(monthly.idxmax()),
    }
    return summary, monthly, cohort_rates


def draw(summary, monthly, cohorts, output):
    fig, grid = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    axes = grid.ravel()
    fig.patch.set_facecolor("#f6f8fc")
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].plot(
        monthly.index.to_timestamp(), monthly / 1e6, color="#1e40a5", linewidth=2
    )
    axes[0].set(title="Delivered revenue", ylabel="R$ million")
    axes[0].tick_params(axis="x", labelrotation=35)
    states = summary["regional_reliability"]
    axes[1].barh(
        [r["state"] for r in states],
        [100 * r["on_time"] for r in states],
        color="#116e72",
    )
    axes[1].set(title="On-time delivery by state", xlabel="% among eligible orders")
    view = cohorts.drop(columns=0) * 100
    image = axes[2].imshow(view, aspect="auto", cmap="Blues", vmin=0)
    axes[2].set(
        title="Delivered-buyer cohorts",
        xlabel="Months after first order",
        ylabel="First-order month",
    )
    axes[2].set_xticks(range(len(view.columns)), view.columns)
    axes[2].set_yticks(range(0, len(view.index), 3), view.index[::3].astype(str))
    fig.colorbar(image, ax=axes[2], label="% active")
    reviews = summary["reviews"]
    bars = axes[3].bar(
        [
            f"On time\n{reviews['on_time_n']:,} orders",
            f"Late\n{reviews['late_n']:,} orders",
        ],
        [reviews["on_time_mean"], reviews["late_mean"]],
        color=["#1e40a5", "#a94524"],
        width=0.55,
    )
    axes[3].set(
        title="Review score by delivery timing", ylabel="Mean order score", ylim=(0, 5)
    )
    axes[3].bar_label(bars, fmt="%.2f", padding=4)
    fig.savefig(output, dpi=145)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    summary, monthly, cohort_rates = analyze(args.release)
    (args.out / "metrics.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n"
    )
    draw(summary, monthly, cohort_rates, args.out / "commerce-insights.png")


if __name__ == "__main__":
    main()
