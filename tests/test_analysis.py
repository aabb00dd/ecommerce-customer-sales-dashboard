from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("scipy")
pytest.importorskip("statsmodels")
pytest.importorskip("matplotlib")

from olist_pipeline.analysis import retention, welch_effect  # noqa: E402


def test_retention_uses_unique_buyers_and_censors_late_cohorts():
    orders = pd.DataFrame(
        {
            "buyer": ["one", "one", "one", "two", "three"],
            "date": pd.to_datetime(
                ["2018-01-02", "2018-02-02", "2018-02-03", "2018-01-15", "2018-07-14"]
            ),
            "order_id": ["a", "b", "c", "d", "e"],
        }
    )
    summary, cohorts = retention(orders)
    assert summary["m1_repeat_buyers"] == 1
    assert summary["m1_eligible_buyers"] == 2
    assert summary["repeat_90d_rate"] == 0.5
    assert pd.isna(cohorts.loc[pd.Period("2018-07"), 1])


def test_welch_sign_and_interval():
    result = welch_effect(pd.Series([4, 4, 5, 5, 5]), pd.Series([1, 2, 2, 3, 3]))
    low, high = result["difference_ci95"]
    assert low < result["on_time_minus_late"] < high
    assert low > 0 and result["cohen_d"] > 0 and result["welch_p"] < 0.01


def test_public_analysis_preserves_kpis():
    import json
    from decimal import Decimal

    evidence = Path(__file__).parents[1] / "docs/evidence/analysis/metrics.json"
    kpis = json.loads(evidence.read_text())["kpis"]
    assert kpis["total_orders"] == 99441
    assert kpis["delivered_orders"] == 96478
    assert kpis["delivered_items"] == 110197
    assert Decimal(kpis["delivered_revenue_brl"]) == Decimal("15419773.75")
