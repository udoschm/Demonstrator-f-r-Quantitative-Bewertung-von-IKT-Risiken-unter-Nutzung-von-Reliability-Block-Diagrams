"""Prüft die vereinfachte Ergebnisdarstellung.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _source() -> str:
    """Liest den benötigten Quelltext für die nachfolgenden Prüfungen ein."""
    return (ROOT / "views" / "results.py").read_text(encoding="utf-8")


def test_results_have_no_internal_tabs():
    """Prüft einen konkreten Anwendungsfall für die vereinfachte Ergebnisansicht."""
    source = _source()
    start = source.index("def render_results() -> None:")
    end = source.index("def _render_dashboard(", start)
    block = source[start:end]

    assert "st.tabs(" not in block
    assert '["Dashboard", "Businesswerte", "Prozesswerte"]' not in block


def test_results_are_one_scroll_sequence():
    """Prüft einen konkreten Anwendungsfall für die vereinfachte Ergebnisansicht."""
    source = _source()
    start = source.index("def render_results() -> None:")
    end = source.index("def _render_dashboard(", start)
    block = source[start:end]

    expected = [
        "_render_dashboard(",
        "_render_business_results_compact(",
        "_render_process_overview_compact(processes)",
        "_render_process_visuals(processes)",
    ]
    positions = [block.index(item) for item in expected]
    assert positions == sorted(positions)

def test_business_duplicate_probability_and_impact_charts_are_removed():
    """Prüft einen konkreten Anwendungsfall für die vereinfachte Ergebnisansicht."""
    source = _source()

    assert "business_probability_figure(" not in source
    assert "business_impact_figure(" not in source
    assert "business_risk_horizontal_figure(" in source
    assert "_render_dashboard_goal_table(business)" in source


def test_process_duplicate_charts_are_removed():
    """Prüft einen konkreten Anwendungsfall für die vereinfachte Ergebnisansicht."""
    source = _source()
    start = source.index("def _render_process_visuals(")
    end = source.index("def _process_order()", start)
    block = source[start:end]

    assert "process_probability_impact_figure(" not in block
    assert "process_ranking_figure(" not in block
    assert "process_risk_figure(" not in block
    assert "process_risk_chain_html(" in block


def test_cross_goal_process_comparison_is_heatmap_only():
    """Prüft einen konkreten Anwendungsfall für die vereinfachte Ergebnisansicht."""
    source = _source()

    assert "process_risk_heatmap_figure(" in source
    assert "process_risk_figure(" not in source
