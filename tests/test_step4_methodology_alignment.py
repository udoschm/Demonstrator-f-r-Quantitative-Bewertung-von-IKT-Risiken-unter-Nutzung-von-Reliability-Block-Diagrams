"""Prüft die methodische Angleichung der Ergebnisdarstellung in Schritt 4."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_result_ui_keeps_goal_specific_probabilities_and_shows_annual_total():
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    assert "stationäre " in source and "Nichtverfügbarkeit aus λ und μ" in source
    assert "Conf, Int und Au sind jährliche Probability-Eingaben" in source
    assert "Gesamtrisikowert pro Jahr" in source
    assert r"R_{p,\mathrm{Ges}}" in source
    assert r"R_{B,\mathrm{Ges}}" in source


def test_business_formula_uses_current_methodology_symbols():
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    assert r"j\in U_B" in source
    assert r"\sum_{\substack{p\\j\in D_p}} I_{j,p,s}" in source
    assert r"I_{B,s} = \frac{R_{B,s}}{P_{B,s}}" in source


def test_rbd_uses_visible_goal_symbols_and_current_headers():
    web = (ROOT / "core" / "rbd_web.py").read_text(encoding="utf-8")
    pdf = (ROOT / "core" / "rbd_pdf.py").read_text(encoding="utf-8")
    assert '"A": "Av – Availability"' in web
    assert "<th>Impact</th>" in web
    assert "<th>Probability</th>" in web
    assert "<th>Risikowert</th>" in web
    assert 'GOAL_SHORT_LABELS = {"A": "Av", "C": "Conf", "I": "Int", "Au": "Au"}' in pdf


def test_calculation_pdf_uses_current_business_and_goal_notation():
    source = (ROOT / "core" / "calculations_pdf.py").read_text(encoding="utf-8")
    assert r"I_{B,j,s}=\sum_{\substack{p\\j\in D_p}}I_{j,p,s}" in source
    assert r"P_{B,s}=1-\prod_{j\in U_B}(1-P_{j,s})" in source
    assert r"R_{B,s}=\sum_{j\in U_B}R_{B,j,s}" in source
    assert r"R_{B,\mathrm{Ges}}" in source
