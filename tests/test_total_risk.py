"""Prüft die additive Aggregation der vier jährlichen monetären Risikobeiträge."""

from math import isclose

import pandas as pd
import pytest

from core.dashboard import business_dashboard_kpis, process_total_risks, total_risk
from core.engine import calculate_business_results, calculate_process_results


def _results(mini_model):
    business = calculate_business_results(
        mini_model["components"], mini_model["direct_usages"],
        mini_model["blocks"], mini_model["block_members"],
    )
    processes = calculate_process_results(
        mini_model["processes"], mini_model["components"],
        mini_model["direct_usages"], mini_model["blocks"], mini_model["block_members"],
    )
    return business, processes


def test_risk_total_adds_each_goal_exactly_once():
    rows = pd.DataFrame({"goal": ["I", "A", "Au", "C"], "risk": [3, 1, 4, 2]})
    assert total_risk(rows) == 10.0


@pytest.mark.parametrize("goals", [
    ["A", "C", "I"],
    ["A", "C", "I", "I"],
    ["A", "C", "I", "Au", "Au"],
])
def test_risk_total_rejects_missing_or_duplicate_goals(goals):
    with pytest.raises(ValueError, match="genau einmal"):
        total_risk(pd.DataFrame({"goal": goals, "risk": [1.0] * len(goals)}))


def test_risk_total_rejects_non_finite_results():
    with pytest.raises(ValueError, match="Ungültiger"):
        total_risk(pd.DataFrame({
            "goal": ["A", "C", "I", "Au"], "risk": [1, 2, float("nan"), 4],
        }))


def test_process_totals_match_business_total(mini_model):
    business, processes = _results(mini_model)
    process_totals = process_total_risks(processes)
    assert process_totals["process_id"].is_unique
    assert isclose(
        float(process_totals["total_risk"].sum()),
        total_risk(business), rel_tol=0, abs_tol=1e-8,
    )
    assert isclose(
        business_dashboard_kpis(business, processes)["total_risk"],
        total_risk(business), rel_tol=0, abs_tol=1e-8,
    )


def test_no_joint_probability_or_impact(mini_model):
    business, processes = _results(mini_model)
    kpis = business_dashboard_kpis(business, processes)
    assert "total_probability" not in kpis
    assert "total_impact" not in kpis
    assert set(kpis["goal_risks"]) == {"A", "C", "I", "Au"}
