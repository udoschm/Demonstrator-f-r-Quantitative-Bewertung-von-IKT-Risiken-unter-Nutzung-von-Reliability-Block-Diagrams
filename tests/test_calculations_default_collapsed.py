"""Prüft den Startzustand der Berechnungsbereiche.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_calculation_sections_start_collapsed():
    """Prüft einen konkreten Anwendungsfall für den Aufklappstatus der Berechnungsabschnitte."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert (
        'if "calculation_sections_expanded" not in st.session_state:'
        in source
    )
    assert "st.session_state.calculation_sections_expanded = False" in source


def test_manual_expand_and_collapse_controls_still_exist():
    """Prüft einen konkreten Anwendungsfall für den Aufklappstatus der Berechnungsabschnitte."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert '"Alles aufklappen"' in source
    assert '"Alles zuklappen"' in source
    assert "st.session_state.calculation_sections_expanded = True" in source
    assert "st.session_state.calculation_sections_expanded = False" in source
