"""Überträgt ein vorhandenes Projekt in die Excel-Vorlage und befüllt auch die vom Tool erzeugten Felder.

Autor: Udo Schmidt
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment

from core.document_metadata import apply_excel_document_metadata
from core.project_io import PROJECT_FORMAT_VERSION, TABLE_SCHEMAS, normalize_and_validate_project


DEFAULT_TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "assets" / "Excel_Importvorlage.xlsx"


# Die vorhandene Vorlage wird kopiert und mit den aktuellen Projektdaten befüllt.
def export_project_excel(
    project: dict[str, Any],
    *,
    template_path: str | Path | None = None,
) -> bytes:
    """Exportiert ein vollständiges Projekt in die Excel-Eingabevorlage.

    Die grünen Eingabefelder werden mit den gespeicherten Projektdaten gefüllt.
    Zusätzlich werden die weißen, vom Tool verwalteten Felder ausgegeben:
    Komponenten-IDs, Prozess-IDs, Z-Block-IDs und die aus λ/μ berechnete
    stationäre Availability-Nichtverfügbarkeit.

    Die Modellierung verwendet weiterhin Prozess- und Komponentennamen als
    Referenzen, damit die Datei ohne Anpassung wieder über den Excel-Import in
    ein leeres oder bestehendes Projekt eingelesen werden kann.
    """
    normalized = _normalize_project(project)
    tables = normalized["tables"]

    path = Path(template_path) if template_path is not None else DEFAULT_TEMPLATE_PATH
    if not path.exists():
        raise ValueError(f"Excel-Vorlage wurde nicht gefunden: {path}")

    try:
        workbook = load_workbook(path)
    except Exception as exc:
        raise ValueError(f"Excel-Vorlage konnte nicht geöffnet werden: {exc}") from exc

    apply_excel_document_metadata(workbook)

    missing = [name for name in ("Übersicht", "Komponenten", "Prozesse", "Modellierung") if name not in workbook.sheetnames]
    if missing:
        raise ValueError("Excel-Vorlage ist unvollständig. Fehlende Blätter: " + ", ".join(missing))

    _write_overview(workbook["Übersicht"], normalized["business_name"])
    _write_components(workbook["Komponenten"], tables["components"])
    _write_processes(workbook["Prozesse"], tables["processes"])
    _write_modeling(
        workbook["Modellierung"],
        components=tables["components"],
        processes=tables["processes"],
        direct_usages=tables["direct_usages"],
        blocks=tables["blocks"],
        block_members=tables["block_members"],
    )

    # Formeln wie Availability werden von Excel beim Öffnen neu berechnet.
    calculation = getattr(workbook, "calculation", None)
    if calculation is not None:
        try:
            calculation.fullCalcOnLoad = True
            calculation.forceFullCalc = True
        except Exception:
            pass

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _normalize_project(project: dict[str, Any]) -> dict[str, Any]:
    """Vereinheitlicht das Projekt für die weitere Verarbeitung."""
    if not isinstance(project, dict):
        raise ValueError("Ungültiges Projektformat für den Excel-Export.")

    tables = project.get("tables", {})
    if not isinstance(tables, dict):
        raise ValueError("Das Projekt enthält keine gültigen Tabellendaten.")

    # project_from_session_state() liefert Listen, interne Aufrufer können aber
    # auch bereits normalisierte DataFrames übergeben. Für beide Formen wird
    # dieselbe zentrale Projektvalidierung verwendet.
    raw_tables: dict[str, list[dict[str, Any]]] = {}
    for key, columns in TABLE_SCHEMAS.items():
        value = tables.get(key, [])
        if isinstance(value, pd.DataFrame):
            dataframe = value.copy()
            for column in columns:
                if column not in dataframe.columns:
                    dataframe[column] = pd.NA
            raw_tables[key] = _records_without_nan(dataframe[columns])
        elif isinstance(value, list):
            raw_tables[key] = value
        else:
            raise ValueError(f"Die Projekttabelle '{key}' hat ein ungültiges Format.")

    return normalize_and_validate_project(
        {
            "format_version": project.get("format_version", PROJECT_FORMAT_VERSION),
            "business_name": str(project.get("business_name", "") or "").strip(),
            "tables": raw_tables,
        }
    )


def _write_overview(sheet: Any, business_name: str) -> None:
    # Der eigentliche Name des Businessobjekts steht in A3. B3 bleibt leer.
    """Schreibt den Namen des Businessobjekts in das Übersichtsblatt der Excel-Datei."""
    sheet["A3"] = str(business_name or "")
    sheet["B3"] = None


def _write_components(sheet: Any, components: pd.DataFrame) -> None:
    """Schreibt die Komponenten in den vorgesehenen Speicher."""
    _clear_data_rows(sheet, start_row=3, max_col=8)

    for row_number, (_, component) in enumerate(components.iterrows(), start=3):
        sheet.cell(row_number, 1, _text(component.get("component_id")))
        sheet.cell(row_number, 2, _text(component.get("name")))
        sheet.cell(row_number, 3, _number(component.get("failure_rate")))
        sheet.cell(row_number, 4, _number(component.get("repair_rate")))

        # Weißes Ausgabefeld: wird aus den beiden grünen Raten berechnet. Die
        # Formel nutzt Prozentpunkte, passend zu den übrigen [%]-Spalten.
        sheet.cell(row_number, 5, f'=IFERROR(C{row_number}/(C{row_number}+D{row_number})*100,"")')
        sheet.cell(row_number, 6, _probability_percent(component.get("direct_probability_c", component.get("probability_c"))))
        sheet.cell(row_number, 7, _probability_percent(component.get("direct_probability_i", component.get("probability_i"))))
        sheet.cell(row_number, 8, _probability_percent(component.get("direct_probability_au", component.get("probability_au"))))

        sheet.cell(row_number, 3).number_format = "0.000000"
        sheet.cell(row_number, 4).number_format = "0.000000"
        for col in range(5, 9):
            sheet.cell(row_number, col).number_format = "0.000000"


def _write_processes(sheet: Any, processes: pd.DataFrame) -> None:
    """Schreibt die Prozesse in den vorgesehenen Speicher."""
    _clear_data_rows(sheet, start_row=3, max_col=4)

    ordered = processes.sort_values("sort_order", kind="stable") if not processes.empty else processes
    for row_number, (_, process) in enumerate(ordered.iterrows(), start=3):
        sheet.cell(row_number, 1, _text(process.get("process_id")))
        sheet.cell(row_number, 2, _text(process.get("name")))
        sheet.cell(row_number, 3, _text(process.get("description")))
        sort_order = _number(process.get("sort_order"))
        sheet.cell(row_number, 4, int(sort_order) if sort_order is not None else None)
        sheet.cell(row_number, 3).alignment = Alignment(wrap_text=True, vertical="top")


def _write_modeling(
    sheet: Any,
    *,
    components: pd.DataFrame,
    processes: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Schreibt die Modellierung in den vorgesehenen Speicher."""
    _clear_data_rows(sheet, start_row=3, max_col=10)

    component_names = {
        _text(row["component_id"]): _text(row["name"])
        for _, row in components.iterrows()
    }
    process_names = {
        _text(row["process_id"]): _text(row["name"])
        for _, row in processes.iterrows()
    }

    process_order = processes.sort_values("sort_order", kind="stable") if not processes.empty else processes
    output_row = 3

    for _, process in process_order.iterrows():
        process_id = _text(process.get("process_id"))
        process_name = process_names.get(process_id, _text(process.get("name")))

        sequence: list[tuple[int, int, str, pd.Series]] = []

        process_direct = direct_usages.loc[
            direct_usages["process_id"].astype(str) == process_id
        ]
        for _, usage in process_direct.iterrows():
            sequence.append((_sequence_value(usage.get("sequence_order")), 0, "direct", usage))

        process_blocks = blocks.loc[
            blocks["process_id"].astype(str) == process_id
        ]
        for _, block in process_blocks.iterrows():
            sequence.append((_sequence_value(block.get("sequence_order")), 1, "block", block))

        sequence.sort(key=lambda item: (item[0], item[1], _text(item[3].get("usage_id" if item[2] == "direct" else "block_id"))))

        for _, _, element_type, element in sequence:
            if element_type == "direct":
                component_id = _text(element.get("component_id"))
                _write_modeling_row(
                    sheet,
                    output_row,
                    block_id=None,
                    process_name=process_name,
                    element_label="direkt",
                    block_name=None,
                    component_name=component_names.get(component_id, component_id),
                    weight_percent=None,
                    impact_a=element.get("impact_a"),
                    impact_c=element.get("impact_c"),
                    impact_i=element.get("impact_i"),
                    impact_au=element.get("impact_au"),
                )
                output_row += 1
                continue

            block_id = _text(element.get("block_id"))
            block_type = _text(element.get("block_type"))
            element_label = "gewichtet" if block_type == "weighted" else "redundant"
            block_name = _text(element.get("name"))

            members = block_members.loc[
                block_members["block_id"].astype(str) == block_id
            ]
            for _, member in members.iterrows():
                component_id = _text(member.get("component_id"))
                weight = member.get("weight")
                weight_percent = (
                    _number(weight) * 100.0
                    if block_type == "weighted" and _number(weight) is not None
                    else None
                )
                _write_modeling_row(
                    sheet,
                    output_row,
                    block_id=block_id,
                    process_name=process_name,
                    element_label=element_label,
                    block_name=block_name,
                    component_name=component_names.get(component_id, component_id),
                    weight_percent=weight_percent,
                    impact_a=member.get("impact_a"),
                    impact_c=member.get("impact_c"),
                    impact_i=member.get("impact_i"),
                    impact_au=member.get("impact_au"),
                )
                output_row += 1


def _write_modeling_row(
    sheet: Any,
    row_number: int,
    *,
    block_id: str | None,
    process_name: str,
    element_label: str,
    block_name: str | None,
    component_name: str,
    weight_percent: float | None,
    impact_a: Any,
    impact_c: Any,
    impact_i: Any,
    impact_au: Any,
) -> None:
    """Schreibt Modellierung Zeile in den vorgesehenen Speicher."""
    values = [
        block_id or None,
        process_name,
        element_label,
        block_name or None,
        component_name,
        weight_percent,
        _number(impact_a),
        _number(impact_c),
        _number(impact_i),
        _number(impact_au),
    ]
    for column, value in enumerate(values, start=1):
        sheet.cell(row_number, column, value)
        sheet.cell(row_number, column).alignment = Alignment(vertical="top", wrap_text=column in {2, 4, 5})

    if weight_percent is not None:
        sheet.cell(row_number, 6).number_format = "0.######"
    for column in range(7, 11):
        sheet.cell(row_number, column).number_format = "#,##0.00"


def _clear_data_rows(sheet: Any, *, start_row: int, max_col: int) -> None:
    # Beim Export wird immer von der Vorlage gestartet. Die zusätzliche Löschung
    # macht die Funktion dennoch robust, falls später eine bereits befüllte
    # Vorlage verwendet wird.
    """Leert die Datenzeilen eines Excel-Blatts, ohne die Vorlage zu verändern."""
    for row in range(start_row, max(sheet.max_row, start_row) + 1):
        for col in range(1, max_col + 1):
            sheet.cell(row, col).value = None


def _sequence_value(value: Any) -> int:
    """Ermittelt Wert für die Modellierungsreihenfolge."""
    number = _number(value)
    if number is None:
        return 10**9
    return int(number)


def _probability_percent(value: Any) -> float | None:
    """Wandelt eine intern gespeicherte Wahrscheinlichkeit in einen Prozentwert für Excel um."""
    number = _number(value)
    return None if number is None else number * 100.0


def _number(value: Any) -> float | None:
    """Bereitet einen Zahlenwert für den Excel-Export auf."""
    if value is None or pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _text(value: Any) -> str:
    """Bereitet einen Textwert für den Excel-Export auf."""
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def _records_without_nan(dataframe: pd.DataFrame) -> list[dict[str, Any]]:
    """Wandelt Tabellenzeilen in Datensätze um und entfernt leere NaN-Werte."""
    records: list[dict[str, Any]] = []
    for record in dataframe.to_dict(orient="records"):
        cleaned: dict[str, Any] = {}
        for key, value in record.items():
            if pd.isna(value):
                cleaned[key] = None
            elif hasattr(value, "item"):
                cleaned[key] = value.item()
            else:
                cleaned[key] = value
        records.append(cleaned)
    return records
