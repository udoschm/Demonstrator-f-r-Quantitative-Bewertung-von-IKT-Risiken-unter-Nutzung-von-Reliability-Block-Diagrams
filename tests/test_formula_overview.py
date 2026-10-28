"""Prüft die dargestellte Formelübersicht.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_complete_formula_overview_is_present_as_latex():
    """Prüft einen konkreten Anwendungsfall für die Formelübersicht der Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert '"Alle verwendeten Formeln"' in source
    assert "st.latex(" in source

    assert r"R = I \cdot P" in source
    assert r"P_{k,\mathrm{Av}} = \frac{\lambda_k}{\lambda_k + \mu_k}" in source
    assert r"\sum_{i=1}^{n} w_i = 1" in source
    assert r"P_{Z,s} &= \sum_{i=1}^{n} w_i P_{i,s}" in source
    assert r"R_{Z,p,s} &= \sum_{i=1}^{n} w_i I_{i,p,s} P_{i,s}" in source

    assert r"P_{Z,\mathrm{Av}} &= \prod_{i=1}^{n} P_{i,\mathrm{Av}}" in source
    assert r"I_{Z,p,\mathrm{Av}} &= \max_{i=1,\ldots,n}" in source

    assert r"1-\left(1-P_{1,s}\right)\left(1-P_{2,s}\right)" in source
    assert r"\max\left(I_{1,p,s},I_{2,p,s}\right)P_{1,s}P_{2,s}" in source

    assert r"P_{p,s}" in source
    assert r"\prod_{d\in D_p}" in source
    assert r"R_{p,s}" in source

    assert r"I_{B,j,s}" in source
    assert r"\sum_{\substack{p\\j\in D_p}} I_{j,p,s}" in source
    assert r"P_{B,s}" in source
    assert r"\prod_{j\in U_B}" in source


def test_calculation_area_uses_latex_not_code_blocks():
    """Prüft einen konkreten Anwendungsfall für die Formelübersicht der Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    start = source.index("def _render_calculations(")
    end = source.index("def _has_modeling()", start)
    calculation_source = source[start:end]

    assert "st.latex(" in calculation_source
    assert "st.code(" not in calculation_source


def test_actual_numeric_steps_use_latex_helpers():
    """Prüft einen konkreten Anwendungsfall für die Formelübersicht der Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "def _compact_block_latex(" in source
    assert "def _latex_decimal(" in source
    assert "def _latex_percent(" in source
    assert "def _latex_currency(" in source
    assert r"\begin{aligned}" in source
    assert r"\frac" in source
