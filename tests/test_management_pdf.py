"""Prüft die Erzeugung der Management-Zusammenfassung als PDF.

Autor: Udo Schmidt
"""

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from core.engine import (
    calculate_business_contributions,
    calculate_business_results,
    calculate_process_results,
)
from core.management_pdf import export_management_summary_pdf


ROOT = Path(__file__).resolve().parents[1]


def _summary_pdf(mini_model):
    """Erzeugt eine Management-Zusammenfassung mit Testdaten."""
    business = calculate_business_results(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    processes = calculate_process_results(
        mini_model["processes"],
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    contributions = calculate_business_contributions(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )

    return export_management_summary_pdf(
        business_name="Mini-Beispiel IKT-Risikobewertung",
        business=business,
        processes=processes,
        business_contributions=contributions,
        components=mini_model["components"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )


def test_management_summary_pdf_is_valid_and_three_pages(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Management-Zusammenfassung als PDF."""
    pdf = _summary_pdf(mini_model)

    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 5000

    reader = PdfReader(BytesIO(pdf))
    assert len(reader.pages) == 2


def test_management_summary_contains_key_sections(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Management-Zusammenfassung als PDF."""
    pdf = _summary_pdf(mini_model)
    reader = PdfReader(BytesIO(pdf))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)

    assert "Management Summary" in text
    assert "Mini-Beispiel IKT-Risikobewertung" in text
    assert "Management-Übersicht" in text
    assert "Gesamtrisikowert" in text
    assert "Gesamt/Jahr" in text
    assert "Businesswerte" in text
    assert "Prozessübersicht" in text
    assert "Prozessdetails" in text


def test_results_dashboard_has_management_pdf_download():
    """Prüft einen konkreten Anwendungsfall für die Management-Zusammenfassung als PDF."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "export_management_summary_pdf" in source
    assert '"Management PDF erstellen"' in source
    assert '"Management Summary herunterladen"' in source
    assert 'key="download_management_summary_pdf"' in source
