"""Prüft die nachvollziehbare Aufbereitung der Rechenschritte.

Autor: Udo Schmidt
"""

from math import isclose
from pathlib import Path

from core.calculation_trace import (
    block_trace,
    business_trace,
    process_trace,
)
from core.engine import calculate_business_results, calculate_process_results


ROOT = Path(__file__).resolve().parents[1]


def test_process_trace_matches_engine(mini_model):
    """Prüft einen konkreten Anwendungsfall für die nachvollziehbaren Berechnungsschritte."""
    trace = process_trace(
        "P1",
        "I",
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )

    results = calculate_process_results(
        mini_model["processes"],
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    row = results.loc[
        (results["process_id"] == "P1")
        & (results["goal"] == "I")
    ].iloc[0]

    assert isclose(trace["result"]["probability"], row["probability"], abs_tol=1e-12)
    assert isclose(trace["result"]["impact"], row["impact"], abs_tol=1e-9)
    assert isclose(trace["result"]["risk"], row["risk"], abs_tol=1e-9)


def test_business_trace_matches_engine(mini_model):
    """Prüft einen konkreten Anwendungsfall für die nachvollziehbaren Berechnungsschritte."""
    trace = business_trace(
        "A",
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )

    results = calculate_business_results(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    row = results.loc[results["goal"] == "A"].iloc[0]

    assert isclose(trace["result"]["probability"], row["probability"], abs_tol=1e-12)
    assert isclose(trace["result"]["impact"], row["impact"], abs_tol=1e-9)
    assert isclose(trace["result"]["risk"], row["risk"], abs_tol=1e-9)


def test_weighted_block_trace_contains_actual_terms(mini_model):
    """Prüft einen konkreten Anwendungsfall für die nachvollziehbaren Berechnungsschritte."""
    trace = block_trace(
        "Z1",
        "I",
        mini_model["components"],
        mini_model["blocks"],
        mini_model["block_members"],
    )

    assert trace["block_type"] == "weighted"
    assert len(trace["members"]) == 2

    probability_sum = sum(
        member["weighted_probability_term"]
        for member in trace["members"]
    )
    risk_sum = sum(
        member["weighted_risk_term"]
        for member in trace["members"]
    )

    assert isclose(
        probability_sum,
        trace["result"]["probability"],
        abs_tol=1e-12,
    )
    assert isclose(
        risk_sum,
        trace["result"]["risk"],
        abs_tol=1e-9,
    )


def test_calculations_are_a_main_navigation_page():
    """Prüft einen konkreten Anwendungsfall für die nachvollziehbaren Berechnungsschritte."""
    results = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    calculations = (ROOT / "views" / "calculations.py").read_text(encoding="utf-8")
    app = (ROOT / "app.py").read_text(encoding="utf-8")

    assert '["Dashboard", "Businesswerte", "Prozesswerte"]' not in results
    assert '"Berechnungen": render_calculations' in app
    assert 'page_header(' in calculations
    assert '"Berechnungen"' in calculations
    assert '_render_calculations(' in calculations

    assert 'key="calculation_goal"' not in results
    assert 'key="calculation_level"' not in results
    assert 'key="calculation_process"' not in results
    assert 'key="calculation_block"' not in results
    assert 'key="calculation_component"' not in results

    assert "st.latex(" in results
    assert r"P_{k,\mathrm{Av}} = \frac{\lambda_k}{\lambda_k + \mu_k}" in results
    assert r"\prod_{d\in D_p}" in results
    assert r"\prod_{j\in U_B}" in results
