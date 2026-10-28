"""Prüft die vollständige Scroll-Darstellung der Prozessansicht.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _block() -> str:
    """Liest den benötigten Quelltextabschnitt für die nachfolgenden Prüfungen ein."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    start = source.index(
        "def _render_process_visuals(processes: pd.DataFrame) -> None:"
    )
    end = source.index("def _process_order()", start)
    return source[start:end]


def test_process_details_are_scroll_based_and_dropdown_free():
    """Prüft einen konkreten Anwendungsfall für die scrollbasierte Prozessdarstellung."""
    block = _block()

    assert "st.selectbox(" not in block
    assert "for goal_index, goal in enumerate(GOAL_LABELS):" in block
    assert 'st.markdown(f"### {GOAL_LABELS[goal]}")' in block


def test_process_chain_and_compact_contributions_remain():
    """Prüft einen konkreten Anwendungsfall für die scrollbasierte Prozessdarstellung."""
    block = _block()

    assert "process_risk_chain_html(" in block
    assert "summary_rows" in block
    assert '"Stärkster Beitrag"' in block
    assert 'with st.expander("Alle technischen Beiträge"):' in block


def test_duplicate_process_charts_are_removed():
    """Prüft einen konkreten Anwendungsfall für die scrollbasierte Prozessdarstellung."""
    block = _block()

    assert "process_probability_impact_figure(" not in block
    assert "process_ranking_figure(" not in block
    assert "process_risk_figure(" not in block
