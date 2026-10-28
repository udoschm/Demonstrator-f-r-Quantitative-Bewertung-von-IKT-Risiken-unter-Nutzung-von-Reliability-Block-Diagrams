"""Prüft die Einbindung der Berechnungsseite in die Hauptnavigation.

Autor: Udo Schmidt
"""

from pathlib import Path

from core.config import NAVIGATION


ROOT = Path(__file__).resolve().parents[1]


def test_calculations_is_in_main_navigation_and_app_renderer():
    """Prüft einen konkreten Anwendungsfall für die Navigation zur Berechnungsseite."""
    app = (ROOT / "app.py").read_text(encoding="utf-8")

    assert "Berechnungen" in NAVIGATION
    assert 'from views.calculations import render_calculations' in app
    assert '"Berechnungen": render_calculations' in app


def test_results_no_longer_contains_calculations_tab():
    """Prüft einen konkreten Anwendungsfall für die Navigation zur Berechnungsseite."""
    results = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert '["Dashboard", "Businesswerte", "Prozesswerte"]' not in results
    assert '["Dashboard", "Businesswerte", "Prozesswerte", "Berechnungen"]' not in results


def test_all_six_steps_have_large_headings_outside_collapsed_content():
    """Prüft einen konkreten Anwendungsfall für die Navigation zur Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    headings = [
        "## 01 · Technische Eingangswerte",
        "## 02 · Technische Detailebene",
        "## 03 · Technische Bausteine",
        "## 04 · Prozesswerte",
        "## 05 · Businessaggregation",
        "## 06 · Business-Ergebnis",
    ]
    for heading in headings:
        assert heading in source

    start = source.index('st.markdown("## 01 · Technische Eingangswerte")')
    expander = source.index('with st.expander(', start)
    assert start < expander

    business = source.index('st.markdown("## 05 · Businessaggregation")')
    business_expander = source.index('with st.expander(', business)
    assert business < business_expander

    result = source.index('st.markdown("## 06 · Business-Ergebnis")')
    result_expander = source.index('with st.expander(', result)
    assert result < result_expander


def test_process_titles_remain_visible_when_process_expanders_are_closed():
    """Prüft einen konkreten Anwendungsfall für die Navigation zur Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert 'st.markdown(f"### {process_id} · {process.name}")' in source
    assert '"Technische Bausteine anzeigen"' in source
    assert '"Prozessberechnung anzeigen"' in source
