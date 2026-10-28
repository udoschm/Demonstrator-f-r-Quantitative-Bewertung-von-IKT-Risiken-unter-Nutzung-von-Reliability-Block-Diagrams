"""Prüft die Visualisierung der Prozesswerte.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_results_page_contains_reduced_process_visualizations():
    """Prüft einen konkreten Anwendungsfall für die Visualisierung der Prozesswerte."""
    results = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "process_risk_heatmap_figure" in results
    assert "process_risk_chain_html" in results
    assert "Heat Map" in results
    assert "Prozessdetails" in results
    assert "Stärkster Beitrag" in results
    assert "process_probability_impact_figure" not in results
    assert "process_ranking_figure" not in results


def test_remaining_process_plotly_chart_has_explicit_key():
    """Prüft einen konkreten Anwendungsfall für die Visualisierung der Prozesswerte."""
    results = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert 'key="results_process_risk_heatmap"' in results
