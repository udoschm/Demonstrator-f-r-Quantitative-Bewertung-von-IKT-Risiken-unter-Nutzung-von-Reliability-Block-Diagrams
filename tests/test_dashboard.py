"""Prüft Kennzahlen und Szenarien der Ergebnisübersicht.

Autor: Udo Schmidt
"""

from math import isclose

from core.dashboard import (
    business_dashboard_kpis,
)
from core.engine import (
    calculate_business_results,
    calculate_process_results,
)


def _business(mini_model):
    """Erstellt Business-Testdaten für die nachfolgenden Prüfungen."""
    return calculate_business_results(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )


def _processes(mini_model):
    """Erstellt Prozess-Testdaten für die nachfolgenden Prüfungen."""
    return calculate_process_results(
        mini_model["processes"],
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )


def test_dashboard_kpis_keep_goals_separate(mini_model):
    """Die Dashboard-KPIs behalten die Einzelwerte und ergänzen die Summe."""
    business = _business(mini_model)
    processes = _processes(mini_model)
    kpis = business_dashboard_kpis(business, processes)

    assert set(kpis["goal_risks"]) == {"A", "C", "I", "Au"}
    for row in business.itertuples():
        assert isclose(kpis["goal_risks"][row.goal], float(row.risk), abs_tol=1e-10)
    assert isclose(kpis["total_risk"], float(business["risk"].sum()), abs_tol=1e-10)
    assert "any_event_probability" not in kpis


def test_results_view_has_dashboard():
    """Prüft einen konkreten Anwendungsfall für die Kennzahlen und Szenarien des Dashboards."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    results = (root / "views" / "results.py").read_text(encoding="utf-8")

    assert '["Dashboard", "Businesswerte", "Prozesswerte"]' not in results
    assert "Management-Übersicht" in results
