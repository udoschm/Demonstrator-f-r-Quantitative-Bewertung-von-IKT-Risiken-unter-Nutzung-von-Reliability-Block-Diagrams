"""Prüft, dass Download-Dateien keine Metadaten von KI-Anbietern enthalten."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

from pypdf import PdfReader

from core.engine import (
    calculate_business_contributions,
    calculate_business_results,
    calculate_process_results,
)
from core.excel_export import export_project_excel
from core.management_pdf import export_management_summary_pdf
from core.calculations_pdf import export_calculation_report_pdf
from core.rbd_pdf import export_rbd_pdf
from core.project_io import PROJECT_FORMAT_VERSION


ROOT = Path(__file__).resolve().parents[1]
CP_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC_NS = "http://purl.org/dc/elements/1.1/"


def _forbidden_marker_present(text: str) -> bool:
    normalized = str(text).lower()
    markers = (
        "open" + "ai",
        "chat" + "gpt",
        "g" + "pt-",
        "anth" + "ropic",
        "cla" + "ude",
    )
    return any(marker in normalized for marker in markers)


def _xlsx_metadata(data: bytes) -> tuple[str, str]:
    """Liest optionale Autor-/Bearbeiter-Metadaten einer Excel-Datei."""
    with zipfile.ZipFile(BytesIO(data)) as archive:
        if "docProps/core.xml" not in archive.namelist():
            return "", ""
        root = ET.fromstring(archive.read("docProps/core.xml"))
    creator = root.findtext(f"{{{DC_NS}}}creator") or ""
    modified_by = root.findtext(f"{{{CP_NS}}}lastModifiedBy") or ""
    return creator, modified_by


def _assert_pdf_metadata_has_no_ai_provider(pdf: bytes) -> None:
    metadata = PdfReader(BytesIO(pdf)).metadata or {}
    combined = " ".join(str(value) for value in metadata.values())
    assert not _forbidden_marker_present(combined)


def test_excel_template_has_no_ai_provider_metadata():
    template = (ROOT / "assets" / "Excel_Importvorlage.xlsx").read_bytes()
    creator, modified_by = _xlsx_metadata(template)
    assert not _forbidden_marker_present(creator + " " + modified_by)


def test_exported_project_excel_has_no_ai_provider_metadata(mini_model):
    project = {
        "format_version": PROJECT_FORMAT_VERSION,
        "business_name": "Mini-Beispiel IKT-Risikobewertung",
        "tables": {
            name: mini_model[name].to_dict(orient="records")
            for name in (
                "components",
                "processes",
                "direct_usages",
                "blocks",
                "block_members",
            )
        },
    }
    creator, modified_by = _xlsx_metadata(export_project_excel(project))
    assert not _forbidden_marker_present(creator + " " + modified_by)


def test_all_downloadable_pdfs_have_no_ai_provider_metadata(mini_model):
    rbd_pdf = export_rbd_pdf(
        business_name="Mini-Beispiel IKT-Risikobewertung",
        processes=mini_model["processes"],
        components=mini_model["components"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )
    calculation_pdf = export_calculation_report_pdf(
        business_name="Mini-Beispiel IKT-Risikobewertung",
        components=mini_model["components"],
        processes=mini_model["processes"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )

    business = calculate_business_results(
        mini_model["components"], mini_model["direct_usages"], mini_model["blocks"], mini_model["block_members"]
    )
    processes = calculate_process_results(
        mini_model["processes"], mini_model["components"], mini_model["direct_usages"], mini_model["blocks"], mini_model["block_members"]
    )
    contributions = calculate_business_contributions(
        mini_model["components"], mini_model["direct_usages"], mini_model["blocks"], mini_model["block_members"]
    )
    management_pdf = export_management_summary_pdf(
        business_name="Mini-Beispiel IKT-Risikobewertung",
        business=business,
        processes=processes,
        business_contributions=contributions,
        components=mini_model["components"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )

    for pdf in (rbd_pdf, calculation_pdf, management_pdf):
        _assert_pdf_metadata_has_no_ai_provider(pdf)
