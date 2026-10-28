"""Prüft Validierung, Vorschau und Zusammenführung des Excel-Imports.

Autor: Udo Schmidt
"""

from __future__ import annotations

from io import BytesIO

import pandas as pd

from core.excel_import import prepare_excel_import
from core.project_io import PROJECT_FORMAT_VERSION, TABLE_SCHEMAS, normalize_and_validate_project


def _workbook_bytes(*, bad_weight: bool = False, jira_c: float = 1.0, process_description: str = "Beschreibung P1", process_position: int = 1, jira_impact_a: float = 10000, business_name: str | None = "Import Business") -> bytes:
    """Erzeugt eine Excel-Arbeitsmappe im Speicher für die Importtests."""
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        pd.DataFrame(
            [
                ["IKT-Risikobewertung mit Reliability Block Diagrams - Übersicht", None],
                ["Businessobjekt", None],
                [business_name, None],
            ]
        ).to_excel(writer, sheet_name="Übersicht", header=False, index=False)

        pd.DataFrame(
            [
                ["Titel", None, None, None, None, None, None, None],
                [
                    "ID",
                    "Name der Komponente",
                    "Ausfallrate λ [1/h]",
                    "Wiederherstellungsrate μ [1/h]",
                    "Availability [%]",
                    "Confidentiality [%]",
                    "Integrity [%]",
                    "Authenticity [%]",
                ],
                [None, "Jira", 0.001, 0.5, None, jira_c, 1.5, 0.8],
                [None, "Splunk", 0.002, 0.5, None, 3.0, 2.5, 2.0],
                [None, "Zabbix", 0.003, 0.5, None, 2.0, 3.0, 1.5],
                [None, "Firewall A", 0.001, 0.5, None, 1.5, 2.0, 1.2],
                [None, "Firewall B", 0.002, 0.5, None, 1.0, 1.8, 1.0],
            ]
        ).to_excel(writer, sheet_name="Komponenten", header=False, index=False)

        pd.DataFrame(
            [
                ["Titel", None, None, None],
                ["ID", "Name des Prozessschritts", "Beschreibung", "Position im Prozessablauf"],
                [None, "Meldung erkennen", process_description, process_position],
                [None, "Maßnahme durchführen", "Beschreibung P2", 2],
            ]
        ).to_excel(writer, sheet_name="Prozesse", header=False, index=False)

        second_weight = 50 if bad_weight else 60
        pd.DataFrame(
            [
                ["Titel", None, None, None, None, None, None, None, None, None],
                [
                    "ID Block (bei gewichtet/redundant)",
                    "ID Prozessschritt",
                    "Baustein (direkt/gewichtet/redundant)",
                    "Name des Blocks (bei gewichtet/redundant)",
                    "Komponente des Blocks",
                    "Gewicht (bei gewichtet)",
                    "Impact A",
                    "Impact C",
                    "Impact I",
                    "Impact Au",
                ],
                [None, "Meldung erkennen", "direkt", None, "Jira", None, jira_impact_a, 20000, 15000, 12000],
                [None, "Meldung erkennen", "gewichtet", "Meldequellen", "Splunk", 40, 8000, 18000, 14000, 10000],
                [None, "Meldung erkennen", "gewichtet", "Meldequellen", "Zabbix", second_weight, 12000, 16000, 13000, 9000],
                [None, "Maßnahme durchführen", "redundant", "Firewall-Funktion", "Firewall A", None, 15000, 25000, 20000, 18000],
                [None, "Maßnahme durchführen", "redundant", "Firewall-Funktion", "Firewall B", None, 15000, 25000, 20000, 18000],
            ]
        ).to_excel(writer, sheet_name="Modellierung", header=False, index=False)

    return output.getvalue()


def _empty_project() -> dict:
    """Erstellt ein leeres Testprojekt für Import- und Exporttests."""
    return {
        "format_version": PROJECT_FORMAT_VERSION,
        "business_name": "",
        "tables": {
            key: pd.DataFrame(columns=columns)
            for key, columns in TABLE_SCHEMAS.items()
        },
    }




def test_excel_import_allows_blank_business_name_and_keeps_open_project_name():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    current = _empty_project()
    current["business_name"] = "Bestehendes Projekt"

    plan = prepare_excel_import(
        _workbook_bytes(business_name=None),
        current,
        update_business_name=True,
    )

    assert plan.is_valid
    assert not plan.errors
    assert plan.business_name == ""
    assert plan.merged_project is not None
    assert plan.merged_project["business_name"] == "Bestehendes Projekt"
    assert plan.merged_project["tables"]["components"]["component_id"].tolist() == [
        "K1", "K2", "K3", "K4", "K5"
    ]


def test_excel_import_reads_business_name_from_a3():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    data = _workbook_bytes(business_name=None)
    from openpyxl import load_workbook
    from io import BytesIO

    workbook = load_workbook(BytesIO(data))
    overview = workbook["Übersicht"]
    overview["A3"] = "Business aus A3"
    overview["B3"] = None
    output = BytesIO()
    workbook.save(output)

    plan = prepare_excel_import(
        output.getvalue(),
        _empty_project(),
        update_business_name=True,
    )

    assert plan.is_valid
    assert plan.business_name == "Business aus A3"
    assert plan.merged_project is not None
    assert plan.merged_project["business_name"] == "Business aus A3"



def test_excel_import_ignores_legacy_business_name_in_b3():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    data = _workbook_bytes(business_name=None)
    from openpyxl import load_workbook
    from io import BytesIO

    workbook = load_workbook(BytesIO(data))
    overview = workbook["Übersicht"]
    overview["A3"] = None
    overview["B3"] = "Alter Name aus B3"
    output = BytesIO()
    workbook.save(output)

    current = _empty_project()
    current["business_name"] = "Aktuelles Projekt"
    plan = prepare_excel_import(
        output.getvalue(),
        current,
        update_business_name=True,
    )

    assert plan.is_valid
    assert plan.business_name == ""
    assert plan.merged_project is not None
    assert plan.merged_project["business_name"] == "Aktuelles Projekt"


def test_excel_import_assigns_ids_and_builds_model():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    plan = prepare_excel_import(
        _workbook_bytes(),
        _empty_project(),
        update_business_name=True,
    )

    assert plan.is_valid
    assert not plan.errors
    assert plan.merged_project is not None
    assert plan.merged_project["business_name"] == "Import Business"

    tables = plan.merged_project["tables"]
    assert tables["components"]["component_id"].tolist() == ["K1", "K2", "K3", "K4", "K5"]
    assert tables["processes"]["process_id"].tolist() == ["P1", "P2"]
    assert tables["direct_usages"]["usage_id"].tolist() == ["U1"]
    assert tables["blocks"]["block_id"].tolist() == ["Z1", "Z2"]
    assert tables["blocks"]["block_type"].tolist() == ["weighted", "redundancy"]

    jira = tables["components"].loc[tables["components"]["name"] == "Jira"].iloc[0]
    assert abs(float(jira["probability_a"]) - 0.001 / 0.501) < 1e-12

    z1_members = tables["block_members"].loc[tables["block_members"]["block_id"] == "Z1"]
    assert z1_members["weight"].tolist() == [0.4, 0.6]


def test_excel_import_updates_existing_names_and_preserves_unmodeled_process():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    current = normalize_and_validate_project(
        {
            "format_version": PROJECT_FORMAT_VERSION,
            "business_name": "Bestehendes Projekt",
            "tables": {
                "components": [
                    {
                        "component_id": "K1",
                        "name": "Jira",
                        "failure_rate": 0.01,
                        "repair_rate": 0.5,
                        "probability_a": 0.01 / 0.51,
                        "probability_c": 0.1,
                        "probability_i": 0.1,
                        "probability_au": 0.1,
                    },
                    {
                        "component_id": "K9",
                        "name": "Altkomponente",
                        "failure_rate": 0.001,
                        "repair_rate": 0.5,
                        "probability_a": 0.001 / 0.501,
                        "probability_c": 0.01,
                        "probability_i": 0.01,
                        "probability_au": 0.01,
                    },
                ],
                "processes": [
                    {"process_id": "P1", "name": "Meldung erkennen", "description": "alt", "sort_order": 1},
                    {"process_id": "P9", "name": "Altprozess", "description": "bleibt", "sort_order": 2},
                ],
                "direct_usages": [
                    {
                        "usage_id": "U1",
                        "process_id": "P1",
                        "component_id": "K1",
                        "sequence_order": 1,
                        "impact_a": 1,
                        "impact_c": 1,
                        "impact_i": 1,
                        "impact_au": 1,
                    },
                    {
                        "usage_id": "U9",
                        "process_id": "P9",
                        "component_id": "K9",
                        "sequence_order": 1,
                        "impact_a": 2,
                        "impact_c": 2,
                        "impact_i": 2,
                        "impact_au": 2,
                    },
                ],
                "blocks": [],
                "block_members": [],
            },
        }
    )

    plan = prepare_excel_import(
        _workbook_bytes(),
        current,
        update_business_name=False,
    )

    assert plan.is_valid
    assert plan.merged_project is not None
    assert plan.merged_project["business_name"] == "Bestehendes Projekt"

    tables = plan.merged_project["tables"]
    jira = tables["components"].loc[tables["components"]["name"] == "Jira"].iloc[0]
    assert jira["component_id"] == "K1"
    assert float(jira["failure_rate"]) == 0.001

    # Der nicht in Excel modellierte Altprozess und seine Nutzung bleiben erhalten.
    assert "P9" in set(tables["processes"]["process_id"])
    assert "U9" in set(tables["direct_usages"]["usage_id"])

    # Passende bestehende Nutzung im importierten Prozess behält ihre ID.
    p1_jira = tables["direct_usages"].loc[
        (tables["direct_usages"]["process_id"] == "P1")
        & (tables["direct_usages"]["component_id"] == "K1")
    ]
    assert p1_jira.iloc[0]["usage_id"] == "U1"
    assert float(p1_jira.iloc[0]["impact_a"]) == 10000


def test_excel_import_rejects_invalid_weight_sum():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    plan = prepare_excel_import(
        _workbook_bytes(bad_weight=True),
        _empty_project(),
        update_business_name=True,
    )

    assert not plan.is_valid
    assert any("Gewichte" in issue.message and "100" in issue.message for issue in plan.errors)


def test_excel_import_marks_identical_components_as_unchanged():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    first = prepare_excel_import(
        _workbook_bytes(),
        _empty_project(),
        update_business_name=True,
    )
    assert first.is_valid
    assert first.merged_project is not None

    second = prepare_excel_import(
        _workbook_bytes(),
        first.merged_project,
        update_business_name=True,
    )

    assert second.is_valid
    assert set(second.components_preview["Aktion"]) == {"Keine Änderung"}
    assert second.summary["components_updated"] == 0
    assert second.summary["components_unchanged"] == 5
    assert second.components_preview.attrs.get("changed_cells") == {}


def test_excel_import_tracks_only_changed_component_values_for_bold_preview():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    first = prepare_excel_import(
        _workbook_bytes(),
        _empty_project(),
        update_business_name=True,
    )
    assert first.is_valid
    assert first.merged_project is not None

    changed = prepare_excel_import(
        _workbook_bytes(jira_c=1.25),
        first.merged_project,
        update_business_name=True,
    )

    assert changed.is_valid
    jira_index = changed.components_preview.index[
        changed.components_preview["Komponente"] == "Jira"
    ][0]
    jira = changed.components_preview.loc[jira_index]
    assert jira["Aktion"] == "Aktualisieren"
    assert float(jira["Conf [%]"]) == 1.25
    assert changed.components_preview.attrs["changed_cells"][jira_index] == ["Conf [%]"]
    assert changed.summary["components_updated"] == 1
    assert changed.summary["components_unchanged"] == 4



def test_excel_import_marks_identical_processes_and_modeling_as_unchanged():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    first = prepare_excel_import(
        _workbook_bytes(),
        _empty_project(),
        update_business_name=True,
    )
    assert first.is_valid
    assert first.merged_project is not None

    second = prepare_excel_import(
        _workbook_bytes(),
        first.merged_project,
        update_business_name=True,
    )

    assert second.is_valid
    assert set(second.processes_preview["Aktion"]) == {"Keine Änderung"}
    assert second.summary["processes_updated"] == 0
    assert second.summary["processes_unchanged"] == 2
    assert second.processes_preview.attrs.get("changed_cells") == {}

    assert set(second.modeling_preview["Aktion"]) == {"Keine Änderung"}
    assert second.summary["modeling_updated"] == 0
    assert second.summary["modeling_unchanged"] == 5
    assert second.modeling_preview.attrs.get("changed_cells") == {}


def test_excel_import_tracks_only_changed_process_values_for_bold_preview():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    first = prepare_excel_import(
        _workbook_bytes(),
        _empty_project(),
        update_business_name=True,
    )
    assert first.is_valid
    assert first.merged_project is not None

    changed = prepare_excel_import(
        _workbook_bytes(process_description="Neue Beschreibung"),
        first.merged_project,
        update_business_name=True,
    )

    assert changed.is_valid
    p1_index = changed.processes_preview.index[
        changed.processes_preview["Prozessschritt"] == "Meldung erkennen"
    ][0]
    p1 = changed.processes_preview.loc[p1_index]
    assert p1["Aktion"] == "Aktualisieren"
    assert p1["Beschreibung"] == "Neue Beschreibung"
    assert changed.processes_preview.attrs["changed_cells"][p1_index] == ["Beschreibung"]
    assert changed.summary["processes_updated"] == 1
    assert changed.summary["processes_unchanged"] == 1


def test_excel_import_tracks_only_changed_modeling_values_for_bold_preview():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    first = prepare_excel_import(
        _workbook_bytes(),
        _empty_project(),
        update_business_name=True,
    )
    assert first.is_valid
    assert first.merged_project is not None

    changed = prepare_excel_import(
        _workbook_bytes(jira_impact_a=12345),
        first.merged_project,
        update_business_name=True,
    )

    assert changed.is_valid
    jira_index = changed.modeling_preview.index[
        (changed.modeling_preview["Prozess"] == "Meldung erkennen")
        & (changed.modeling_preview["Komponente"] == "Jira")
    ][0]
    jira = changed.modeling_preview.loc[jira_index]
    assert jira["Aktion"] == "Aktualisieren"
    assert float(jira["Impact Av"]) == 12345
    assert changed.modeling_preview.attrs["changed_cells"][jira_index] == ["Impact Av"]
    assert changed.summary["modeling_updated"] == 1
    assert changed.summary["modeling_unchanged"] == 4



def test_excel_import_does_not_delete_modeling_rows_missing_from_excel():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    first = prepare_excel_import(
        _workbook_bytes(),
        _empty_project(),
        update_business_name=True,
    )
    assert first.is_valid
    assert first.merged_project is not None

    # Aus der zweiten Excel-Datei wird die direkte Jira-Modellierungszeile entfernt.
    # Der Import darf den bereits vorhandenen U1-Eintrag trotzdem nicht löschen.
    data = _workbook_bytes()
    from openpyxl import load_workbook
    workbook = load_workbook(BytesIO(data))
    sheet = workbook["Modellierung"]
    sheet.delete_rows(3, 1)
    output = BytesIO()
    workbook.save(output)

    second = prepare_excel_import(
        output.getvalue(),
        first.merged_project,
        update_business_name=True,
    )

    assert second.is_valid, [issue.label for issue in second.errors]
    assert second.merged_project is not None
    direct = second.merged_project["tables"]["direct_usages"]
    jira = direct.loc[direct["usage_id"].astype(str) == "U1"]
    assert len(jira) == 1
    assert float(jira.iloc[0]["impact_a"]) == 10000
    assert "Entfernen" not in set(second.modeling_preview.get("Aktion", []))


def _modify_workbook(data: bytes, sheet_name: str, cell: str, value) -> bytes:
    """Ändert gezielt Werte einer Test-Arbeitsmappe."""
    from openpyxl import load_workbook

    workbook = load_workbook(BytesIO(data))
    workbook[sheet_name][cell] = value
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def test_excel_import_marks_invalid_component_field_for_red_preview():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    data = _modify_workbook(_workbook_bytes(), "Komponenten", "F3", 150)
    plan = prepare_excel_import(data, _empty_project(), update_business_name=True)

    assert not plan.is_valid
    assert plan.components_preview.attrs["invalid_cells"][0] == ["Conf [%]"]


def test_excel_import_marks_invalid_process_field_for_red_preview():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    data = _modify_workbook(_workbook_bytes(), "Prozesse", "D3", 0)
    plan = prepare_excel_import(data, _empty_project(), update_business_name=True)

    assert not plan.is_valid
    assert plan.processes_preview.attrs["invalid_cells"][0] == ["Position"]


def test_excel_import_marks_all_weights_of_invalid_weight_block_for_red_preview():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    plan = prepare_excel_import(
        _workbook_bytes(bad_weight=True),
        _empty_project(),
        update_business_name=True,
    )

    assert not plan.is_valid
    invalid = plan.modeling_preview.attrs["invalid_cells"]
    # Zeilen 2 und 3 der Vorschau sind die beiden Mitglieder des gewichteten Blocks.
    assert "Gewicht [%]" in invalid[1]
    assert "Gewicht [%]" in invalid[2]


def test_excel_import_marks_invalid_modeling_impact_for_red_preview():
    """Prüft einen konkreten Anwendungsfall für den Excel-Import und seine Validierung."""
    data = _modify_workbook(_workbook_bytes(), "Modellierung", "G3", -1)
    plan = prepare_excel_import(data, _empty_project(), update_business_name=True)

    assert not plan.is_valid
    assert plan.modeling_preview.attrs["invalid_cells"][0] == ["Impact Av"]
