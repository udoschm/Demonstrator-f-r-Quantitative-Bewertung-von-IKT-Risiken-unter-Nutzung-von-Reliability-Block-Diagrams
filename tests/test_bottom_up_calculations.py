"""Prüft die Bottom-up-Berechnung des Bewertungsmodells.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_calculations_are_bottom_up_without_filters():
    """Prüft einen konkreten Anwendungsfall für die Bottom-up-Darstellung der Berechnungen."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    calculation_start = source.index("def _render_calculations(")
    calculation_end = source.index("def _has_modeling()", calculation_start)
    calculation_source = source[calculation_start:calculation_end]

    assert "01 · Technische Eingangswerte" in calculation_source
    assert "02 · Technische Detailebene" in calculation_source
    assert "03 · Technische Bausteine" in calculation_source
    assert "04 · Prozesswerte" in calculation_source
    assert "05 · Businessaggregation" in calculation_source
    assert "06 · Business-Ergebnis" in calculation_source

    assert "st.selectbox(" not in calculation_source
    assert "st.radio(" not in calculation_source
    assert "st.tabs(" not in calculation_source


def test_calculation_sections_are_collapsible_and_default_open():
    """Prüft einen konkreten Anwendungsfall für die Bottom-up-Darstellung der Berechnungen."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert 'st.session_state.calculation_sections_expanded = True' in source
    assert '"Alles aufklappen"' in source
    assert '"Alles zuklappen"' in source
    assert 'key="calculation_expand_all"' in source
    assert 'key="calculation_collapse_all"' in source
    assert "with st.expander(" in source
    assert "expanded=_calculation_sections_expanded()" in source


def test_major_areas_and_each_process_use_expanders():
    """Prüft einen konkreten Anwendungsfall für die Bottom-up-Darstellung der Berechnungen."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert '"## 01 · Technische Eingangswerte"' in source
    assert '"## 02 · Technische Detailebene"' in source
    assert '"## 03 · Technische Bausteine"' in source
    assert '"## 04 · Prozesswerte"' in source
    assert '"## 05 · Businessaggregation"' in source
    assert '"## 06 · Business-Ergebnis"' in source
    assert 'with st.expander(' in source
    assert 'len(entries)' in source


def test_jump_navigation_remains_available():
    """Prüft einen konkreten Anwendungsfall für die Bottom-up-Darstellung der Berechnungen."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "calc-jump-nav" in source
    assert 'href="#calc-inputs"' in source
    assert 'href="#calc-processes"' in source
    assert 'href="#calc-business"' in source
    assert 'href="#calc-result"' in source


def test_real_calculation_values_remain_visible_as_latex():
    """Prüft einen konkreten Anwendungsfall für die Bottom-up-Darstellung der Berechnungen."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert r"P_{k,\mathrm{Av}} = \frac{\lambda_k}{\lambda_k + \mu_k}" in source
    assert r"R = I \cdot P" in source
    assert "_compact_block_latex(" in source
    assert "st.latex(" in source
    assert "Probability derselben technischen Komponente" in source
