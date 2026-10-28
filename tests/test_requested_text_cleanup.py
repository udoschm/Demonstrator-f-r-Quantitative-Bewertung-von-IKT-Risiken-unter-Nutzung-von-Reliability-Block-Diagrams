"""Prüft gezielt entfernte oder angepasste Oberflächentexte.

Autor: Udo Schmidt
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_requested_web_texts_are_removed():
    """Prüft einen konkreten Anwendungsfall für die Entfernung nicht mehr gewünschter Texte."""
    results = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    calculations = (ROOT / "views" / "calculations.py").read_text(encoding="utf-8")

    assert "Die wichtigsten Kennzahlen auf einen Blick." not in results
    assert "Risk je Prozess und Schutzziel." not in results
    assert "Optionaler Zusatz zur Kernberechnung." not in results
    assert "Die fünf Berechnungsschritte sind auch im zugeklappten Zustand" not in calculations
    assert "Die Übersicht enthält die Formeln, die im aktuellen Demonstrator" not in results


def test_calculation_pdf_is_named_berechnungen_everywhere():
    """Prüft einen konkreten Anwendungsfall für die Entfernung nicht mehr gewünschter Texte."""
    view = (ROOT / "views" / "calculations.py").read_text(encoding="utf-8")
    pdf = (ROOT / "core" / "calculations_pdf.py").read_text(encoding="utf-8")

    assert "Berechnungsnachweis" not in view
    assert "Berechnungsnachweis" not in pdf
    assert 'title="Berechnungen"' in pdf
    assert 'Paragraph("Berechnungen", styles["title"])' in pdf
    assert "_Berechnungen" in view
