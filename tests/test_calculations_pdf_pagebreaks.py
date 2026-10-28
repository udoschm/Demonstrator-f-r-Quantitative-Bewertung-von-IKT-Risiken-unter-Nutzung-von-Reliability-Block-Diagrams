"""Prüft Seitenumbrüche im Berechnungs-PDF.

Autor: Udo Schmidt
"""

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from core.calculations_pdf import export_calculation_report_pdf


ROOT = Path(__file__).resolve().parents[1]


def _pdf(mini_model):
    """Erzeugt ein PDF mit Testdaten für die nachfolgenden Prüfungen."""
    return export_calculation_report_pdf(
        business_name="Mini-Beispiel",
        components=mini_model["components"],
        processes=mini_model["processes"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )


def test_cover_and_each_main_section_start_on_different_pages(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Seitenumbrüche im Berechnungsbericht."""
    reader = PdfReader(BytesIO(_pdf(mini_model)))
    pages = [(page.extract_text() or "") for page in reader.pages]

    markers = [
        "Berechnungen",
        "01 - Technische Eingangswerte",
        "02 - Technische Detailebene",
        "03 - Technische Bausteine",
        "04 - Prozesswerte",
        "05 - Businessaggregation",
        "06 - Business-Ergebnis",
    ]

    marker_pages = {}
    for marker in markers:
        hits = [index for index, text in enumerate(pages) if marker in text]
        assert hits, f"{marker} fehlt im PDF"
        marker_pages[marker] = hits[0]

    assert marker_pages["Berechnungen"] == 0
    assert marker_pages["01 - Technische Eingangswerte"] > 0

    main_pages = [
        marker_pages["01 - Technische Eingangswerte"],
        marker_pages["02 - Technische Detailebene"],
        marker_pages["03 - Technische Bausteine"],
        marker_pages["04 - Prozesswerte"],
        marker_pages["05 - Businessaggregation"],
        marker_pages["06 - Business-Ergebnis"],
    ]
    assert main_pages == sorted(main_pages)
    assert len(set(main_pages)) == 6


def test_pdf_uses_conditional_breaks_for_subsections():
    """Prüft einen konkreten Anwendungsfall für die Seitenumbrüche im Berechnungsbericht."""
    source = (ROOT / "core" / "calculations_pdf.py").read_text(
        encoding="utf-8"
    )

    assert "CondPageBreak" in source
    assert "CondPageBreak(48 * mm)" in source
    assert "CondPageBreak(55 * mm)" in source
    assert "CondPageBreak(58 * mm)" in source
    assert "CondPageBreak(30 * mm)" in source
    assert "CondPageBreak(34 * mm)" in source
    assert "KeepTogether(goal_story)" in source
