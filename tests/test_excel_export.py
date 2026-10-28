"""Prüft den Excel-Export eines Projekts.

Autor: Udo Schmidt
"""

from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from core.excel_export import export_project_excel
from core.excel_import import prepare_excel_import
from core.project_io import PROJECT_FORMAT_VERSION, TABLE_SCHEMAS, normalize_and_validate_project


def _project() -> dict:
    """Erstellt ein Testprojekt für die nachfolgenden Prüfungen."""
    return {
        "format_version": PROJECT_FORMAT_VERSION,
        "business_name": "Export Business",
        "tables": {
            "components": [
                {
                    "component_id": "K1",
                    "name": "Jira",
                    "failure_rate": 0.001,
                    "repair_rate": 0.5,
                    "probability_a": 0.001 / 0.501,
                    "probability_c": 0.01,
                    "probability_i": 0.015,
                    "probability_au": 0.008,
                },
                {
                    "component_id": "K2",
                    "name": "Splunk",
                    "failure_rate": 0.002,
                    "repair_rate": 0.5,
                    "probability_a": 0.002 / 0.502,
                    "probability_c": 0.03,
                    "probability_i": 0.025,
                    "probability_au": 0.02,
                },
                {
                    "component_id": "K3",
                    "name": "Zabbix",
                    "failure_rate": 0.003,
                    "repair_rate": 0.5,
                    "probability_a": 0.003 / 0.503,
                    "probability_c": 0.02,
                    "probability_i": 0.03,
                    "probability_au": 0.015,
                },
                {
                    "component_id": "K4",
                    "name": "Firewall A",
                    "failure_rate": 0.001,
                    "repair_rate": 0.5,
                    "probability_a": 0.001 / 0.501,
                    "probability_c": 0.015,
                    "probability_i": 0.02,
                    "probability_au": 0.012,
                },
                {
                    "component_id": "K5",
                    "name": "Firewall B",
                    "failure_rate": 0.002,
                    "repair_rate": 0.5,
                    "probability_a": 0.002 / 0.502,
                    "probability_c": 0.01,
                    "probability_i": 0.018,
                    "probability_au": 0.01,
                },
            ],
            "processes": [
                {
                    "process_id": "P1",
                    "name": "Meldung erkennen",
                    "description": "Beschreibung P1",
                    "sort_order": 1,
                },
                {
                    "process_id": "P2",
                    "name": "Maßnahme durchführen",
                    "description": "Beschreibung P2",
                    "sort_order": 2,
                },
            ],
            "direct_usages": [
                {
                    "usage_id": "U1",
                    "process_id": "P1",
                    "component_id": "K1",
                    "sequence_order": 1,
                    "impact_a": 10000,
                    "impact_c": 20000,
                    "impact_i": 15000,
                    "impact_au": 12000,
                }
            ],
            "blocks": [
                {
                    "block_id": "Z1",
                    "process_id": "P1",
                    "name": "Meldequellen",
                    "block_type": "weighted",
                    "sequence_order": 2,
                },
                {
                    "block_id": "Z2",
                    "process_id": "P2",
                    "name": "Firewall-Funktion",
                    "block_type": "redundancy",
                    "sequence_order": 1,
                },
            ],
            "block_members": [
                {
                    "block_id": "Z1",
                    "process_id": "P1",
                    "component_id": "K2",
                    "weight": 0.4,
                    "impact_a": 8000,
                    "impact_c": 18000,
                    "impact_i": 14000,
                    "impact_au": 10000,
                },
                {
                    "block_id": "Z1",
                    "process_id": "P1",
                    "component_id": "K3",
                    "weight": 0.6,
                    "impact_a": 12000,
                    "impact_c": 16000,
                    "impact_i": 13000,
                    "impact_au": 9000,
                },
                {
                    "block_id": "Z2",
                    "process_id": "P2",
                    "component_id": "K4",
                    "weight": None,
                    "impact_a": 15000,
                    "impact_c": 25000,
                    "impact_i": 20000,
                    "impact_au": 18000,
                },
                {
                    "block_id": "Z2",
                    "process_id": "P2",
                    "component_id": "K5",
                    "weight": None,
                    "impact_a": 15000,
                    "impact_c": 25000,
                    "impact_i": 20000,
                    "impact_au": 18000,
                },
            ],
        },
    }


def _empty_project() -> dict:
    """Erstellt ein leeres Testprojekt für Import- und Exporttests."""
    return {
        "format_version": PROJECT_FORMAT_VERSION,
        "business_name": "",
        "tables": {key: [] for key in TABLE_SCHEMAS},
    }


def test_excel_export_fills_tool_fields_and_project_data():
    """Prüft einen konkreten Anwendungsfall für den Excel-Export eines Projekts."""
    data = export_project_excel(_project())
    workbook = load_workbook(BytesIO(data), data_only=False)

    assert workbook["Übersicht"]["A3"].value == "Export Business"
    assert workbook["Übersicht"]["B3"].value is None

    components = workbook["Komponenten"]
    assert components["A3"].value == "K1"
    assert components["B3"].value == "Jira"
    assert components["C3"].value == 0.001
    assert components["D3"].value == 0.5
    assert components["E3"].value == '=IFERROR(C3/(C3+D3)*100,"")'
    assert components["F3"].value == 1.0
    assert components["G3"].value == 1.5
    assert components["H3"].value == 0.8

    processes = workbook["Prozesse"]
    assert processes["A3"].value == "P1"
    assert processes["B3"].value == "Meldung erkennen"
    assert processes["D3"].value == 1

    modeling = workbook["Modellierung"]
    assert [modeling.cell(3, col).value for col in range(1, 7)] == [
        None,
        "Meldung erkennen",
        "direkt",
        None,
        "Jira",
        None,
    ]
    assert [modeling.cell(4, col).value for col in range(1, 7)] == [
        "Z1",
        "Meldung erkennen",
        "gewichtet",
        "Meldequellen",
        "Splunk",
        40.0,
    ]
    assert [modeling.cell(5, col).value for col in range(1, 7)] == [
        "Z1",
        "Meldung erkennen",
        "gewichtet",
        "Meldequellen",
        "Zabbix",
        60.0,
    ]
    assert modeling["A6"].value == "Z2"
    assert modeling["C6"].value == "redundant"
    assert modeling["F6"].value is None


def test_exported_excel_can_be_reimported_into_empty_project():
    """Prüft einen konkreten Anwendungsfall für den Excel-Export eines Projekts."""
    exported = export_project_excel(_project())
    plan = prepare_excel_import(
        exported,
        _empty_project(),
        update_business_name=True,
    )

    assert plan.is_valid, [issue.label for issue in plan.errors]
    assert plan.merged_project is not None
    assert plan.merged_project["business_name"] == "Export Business"

    tables = plan.merged_project["tables"]
    assert tables["components"]["component_id"].tolist() == ["K1", "K2", "K3", "K4", "K5"]
    assert tables["processes"]["process_id"].tolist() == ["P1", "P2"]
    assert tables["blocks"]["block_id"].tolist() == ["Z1", "Z2"]
    assert tables["blocks"]["block_type"].tolist() == ["weighted", "redundancy"]
    z1 = tables["block_members"].loc[tables["block_members"]["block_id"] == "Z1"]
    assert z1["weight"].tolist() == [0.4, 0.6]


def test_overview_view_exposes_excel_import_and_current_project_download():
    """Prüft einen konkreten Anwendungsfall für den Excel-Export eines Projekts."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    overview = (root / "views" / "overview.py").read_text(encoding="utf-8")
    tools = (root / "views" / "excel_tools.py").read_text(encoding="utf-8")
    projects = (root / "views" / "projects.py").read_text(encoding="utf-8")

    assert "render_excel_tools" in overview
    assert "export_project_excel" in tools
    assert '"Excel-Vorlage herunterladen"' in tools
    assert '"Aktuelles Projekt als Excel herunterladen"' in tools
    assert '"download_current_project_excel_import_tab"' in tools
    assert '"Excel-Import"' in tools
    assert '"Excel-Export"' not in tools
    assert '"Anleitung"' in tools
    assert 'st.tabs' in tools
    assert "st.expander(\"Anleitung für Excel-Import und -Export\"" not in tools
    assert "export_project_excel" not in projects
