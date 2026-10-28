"""Prüft Inhalt und Erzeugung des Berechnungs-PDFs.

Autor: Udo Schmidt
"""

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from reportlab.graphics.shapes import Drawing

from core.calculations_pdf import (
    _math_formula_drawing,
    export_calculation_report_pdf,
)


ROOT = Path(__file__).resolve().parents[1]


def _calculation_pdf(mini_model):
    """Erzeugt einen Berechnungsbericht mit Testdaten."""
    return export_calculation_report_pdf(
        business_name="Mini-Beispiel IKT-Risikobewertung",
        components=mini_model["components"],
        processes=mini_model["processes"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )


def test_calculation_pdf_is_valid(mini_model):
    """Prüft einen konkreten Anwendungsfall für den Berechnungsbericht als PDF."""
    pdf = _calculation_pdf(mini_model)

    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 10000

    reader = PdfReader(BytesIO(pdf))
    assert len(reader.pages) >= 5


def test_calculation_pdf_contains_all_five_bottom_up_steps(mini_model):
    """Prüft einen konkreten Anwendungsfall für den Berechnungsbericht als PDF."""
    pdf = _calculation_pdf(mini_model)
    reader = PdfReader(BytesIO(pdf))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)

    assert "Berechnungen" in text
    assert "01 - Technische Eingangswerte" in text
    assert "02 - Technische Detailebene" in text
    assert "03 - Technische Bausteine" in text
    assert "04 - Prozesswerte" in text
    assert "05 - Businessaggregation" in text
    assert "06 - Business-Ergebnis" in text
    assert "Mini-Beispiel IKT-Risikobewertung" in text


def test_calculation_view_has_pdf_download():
    """Prüft einen konkreten Anwendungsfall für den Berechnungsbericht als PDF."""
    source = (ROOT / "views" / "calculations.py").read_text(encoding="utf-8")

    assert "export_calculation_report_pdf" in source
    assert '"PDF erstellen"' in source
    assert '"PDF herunterladen"' in source
    assert 'key="download_calculation_report_pdf"' in source


def test_math_formula_renderer_creates_vector_drawing():
    """Prüft einen konkreten Anwendungsfall für den Berechnungsbericht als PDF."""
    drawing = _math_formula_drawing(
        r"P_{k,\mathrm{Av}}=\frac{\lambda_k}{\lambda_k+\mu_k}",
        max_width=500,
        font_size=11,
    )

    assert isinstance(drawing, Drawing)
    assert drawing.width > 20
    assert drawing.height > 5


def test_calculation_pdf_uses_mathtext_formula_rendering():
    """Prüft einen konkreten Anwendungsfall für den Berechnungsbericht als PDF."""
    source = (ROOT / "core" / "calculations_pdf.py").read_text(encoding="utf-8")

    assert "math_to_image(" in source
    assert "svg2rlg(" in source
    assert "_math_formula_box(" in source
    assert r"P_{k,\mathrm{Av}}=\frac{\lambda_k}{\lambda_k+\mu_k}" in source
    assert r"P_{p,s}=1-\prod_{d\in D_p}(1-P_{d,s})" in source
