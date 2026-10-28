"""Prüft die kompakte Darstellung von Prozessbeiträgen.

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


def test_contributions_are_compact_summary():
    """Prüft einen konkreten Anwendungsfall für die kompakte Darstellung von Risikobeiträgen."""
    block = _block()

    assert "summary_rows = []" in block
    assert '"Stärkster Beitrag"' in block
    assert '"Beitrag"' in block
    assert '"Anteil"' in block


def test_full_details_are_in_one_expander_per_goal():
    """Prüft einen konkreten Anwendungsfall für die kompakte Darstellung von Risikobeiträgen."""
    block = _block()

    assert "detail_rows = []" in block
    assert 'with st.expander("Alle technischen Beiträge"):' in block
    assert "pd.DataFrame(detail_rows)" in block
