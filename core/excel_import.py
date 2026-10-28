"""Liest die Excel-Vorlage ein, prüft die Eingaben und bereitet den nicht-destruktiven Import in ein Projekt vor.

Autor: Udo Schmidt
"""

from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
import math
import re
from typing import Any

import pandas as pd

from core.calculations import probability_of_unavailability
from core.project_io import PROJECT_FORMAT_VERSION, TABLE_SCHEMAS, normalize_and_validate_project


REQUIRED_SHEETS = ("Übersicht", "Komponenten", "Prozesse", "Modellierung")


@dataclass(frozen=True)
class ImportIssue:
    """Beschreibt einen Fehler oder Hinweis, der bei der Prüfung eines Excel-Imports entsteht."""
    severity: str
    message: str
    sheet: str | None = None
    row: int | None = None
    column: str | None = None
    related_rows: tuple[int, ...] = ()

    @property
    def label(self) -> str:
        """Liefert eine lesbare Bezeichnung für den aktuellen Eintrag."""
        location = ""
        if self.sheet:
            location = self.sheet
            if self.row is not None:
                location += f" · Zeile {self.row}"
            location += ": "
        return f"{location}{self.message}"


@dataclass
class ExcelImportPlan:
    """Bündelt Vorschau, Prüfergebnisse und zusammengeführte Daten eines Excel-Imports."""
    business_name: str = ""
    issues: list[ImportIssue] = field(default_factory=list)
    components_preview: pd.DataFrame = field(default_factory=pd.DataFrame)
    processes_preview: pd.DataFrame = field(default_factory=pd.DataFrame)
    modeling_preview: pd.DataFrame = field(default_factory=pd.DataFrame)
    summary: dict[str, int] = field(default_factory=dict)
    merged_project: dict[str, Any] | None = None

    @property
    def errors(self) -> list[ImportIssue]:
        """Liefert alle blockierenden Fehler des Importplans."""
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[ImportIssue]:
        """Liefert alle Warnungen des Importplans."""
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def is_valid(self) -> bool:
        """Prüft, ob der Importplan ohne blockierende Fehler angewendet werden kann."""
        return not self.errors and self.merged_project is not None


# Zentraler Einstieg: Datei lesen, prüfen und daraus eine Importvorschau erstellen.
def prepare_excel_import(
    data: bytes,
    current_project: dict[str, Any],
    *,
    update_business_name: bool,
) -> ExcelImportPlan:
    """
    Liest die THD-RBD-Excelvorlage, validiert sie gegen das aktuell geöffnete
    Projekt und baut einen noch nicht angewendeten Merge-Plan.

    Merge-Regeln:
    - Komponenten und Prozesse werden case-insensitiv über ihren Namen erkannt.
      Bestehende Einträge werden aktualisiert, neue Einträge erhalten Tool-IDs.
    - Die Modellierung wird nicht-destruktiv zusammengeführt: passende Einträge
      werden aktualisiert, neue ergänzt und in Excel fehlende Einträge bleiben
      im Projekt erhalten. Ein Löschen über den Excel-Import ist nicht möglich.
    - K-/P-/Z-/U-IDs werden ausschließlich vom Tool vergeben bzw. bei passenden
      bestehenden Einträgen beibehalten.
    """
    plan = ExcelImportPlan()

    try:
        sheets = pd.read_excel(
            BytesIO(data),
            sheet_name=None,
            header=None,
            engine="openpyxl",
            dtype=object,
        )
    except Exception as exc:
        plan.issues.append(
            ImportIssue(
                "error",
                f"Die Excel-Datei konnte nicht gelesen werden: {exc}",
            )
        )
        return plan

    missing_sheets = [sheet for sheet in REQUIRED_SHEETS if sheet not in sheets]
    if missing_sheets:
        plan.issues.append(
            ImportIssue(
                "error",
                "Erforderliche Tabellenblätter fehlen: " + ", ".join(missing_sheets) + ".",
            )
        )
        return plan

    business_name = _parse_business_name(sheets["Übersicht"], plan.issues)
    components = _parse_components(sheets["Komponenten"], plan.issues)
    processes = _parse_processes(sheets["Prozesse"], plan.issues)
    modeling = _parse_modeling(sheets["Modellierung"], plan.issues)
    plan.business_name = business_name

    _validate_import_tables(
        business_name=business_name,
        components=components,
        processes=processes,
        modeling=modeling,
        issues=plan.issues,
    )

    current = _normalize_current_project(current_project)
    _validate_references_against_project(
        components=components,
        processes=processes,
        modeling=modeling,
        current=current,
        issues=plan.issues,
    )

    if plan.errors:
        plan.components_preview = _basic_component_preview(components)
        plan.processes_preview = _basic_process_preview(processes)
        plan.modeling_preview = _basic_modeling_preview(modeling)
        _attach_invalid_cells(plan.components_preview, components, plan.errors, "Komponenten")
        _attach_invalid_cells(plan.processes_preview, processes, plan.errors, "Prozesse")
        _attach_invalid_cells(plan.modeling_preview, modeling, plan.errors, "Modellierung")
        return plan

    try:
        merged, previews, summary, merge_warnings = _build_merged_project(
            business_name=business_name,
            components=components,
            processes=processes,
            modeling=modeling,
            current=current,
            update_business_name=update_business_name,
        )
    except ValueError as exc:
        plan.issues.append(ImportIssue("error", str(exc)))
        plan.components_preview = _basic_component_preview(components)
        plan.processes_preview = _basic_process_preview(processes)
        plan.modeling_preview = _basic_modeling_preview(modeling)
        _attach_invalid_cells(plan.components_preview, components, plan.errors, "Komponenten")
        _attach_invalid_cells(plan.processes_preview, processes, plan.errors, "Prozesse")
        _attach_invalid_cells(plan.modeling_preview, modeling, plan.errors, "Modellierung")
        return plan

    plan.issues.extend(merge_warnings)
    plan.components_preview = previews["components"]
    plan.processes_preview = previews["processes"]
    plan.modeling_preview = previews["modeling"]
    plan.summary = summary
    plan.merged_project = merged
    return plan


def _parse_business_name(sheet: pd.DataFrame, issues: list[ImportIssue]) -> str:
    # Der Name des Businessobjekts wird ausschließlich aus Zelle A3 gelesen.
    # Die Zelle darf leer bleiben; dann wird der Name des geöffneten Projekts beibehalten.
    """Liest den Namen des Businessobjekts aus der Excel-Datei ein und bereitet die Werte auf."""
    if sheet.shape[0] >= 3 and sheet.shape[1] >= 1:
        return _clean_text(sheet.iat[2, 0])
    return ""


def _parse_components(sheet: pd.DataFrame, issues: list[ImportIssue]) -> pd.DataFrame:
    """Liest die Komponenten aus der Excel-Datei ein und bereitet die Werte auf."""
    aliases = {
        "name": ["Name der Komponente", "Komponente", "Name"],
        "failure_rate": ["Ausfallrate λ [1/h]", "Ausfallrate λ", "Ausfallrate"],
        "repair_rate": [
            "Wiederherstellungsrate μ [1/h]", "Wiederherstellungsrate μ", "Wiederherstellungsrate",
            "Reparaturrate μ [1/h]", "Reparaturrate μ", "Reparaturrate",
        ],
        "probability_c_pct": ["P_Conf · Confidentiality [%]", "P_Conf [%]", "Confidentiality [%]", "Confidentiality"],
        "probability_i_pct": ["P_Int · Integrity [%]", "P_Int [%]", "Integrity [%]", "Integrity"],
        "probability_au_pct": ["P_Au · Authenticity [%]", "P_Au [%]", "Authenticity [%]", "Authenticity"],
    }
    header_row, mapping = _find_header(sheet, aliases)
    if header_row is None:
        issues.append(
            ImportIssue(
                "error",
                "Die Kopfzeile der Komponentenliste wurde nicht erkannt.",
                "Komponenten",
            )
        )
        return pd.DataFrame(columns=[*aliases, "source_row"])

    missing = [key for key in aliases if key not in mapping]
    if missing:
        labels = ", ".join(missing)
        issues.append(
            ImportIssue(
                "error",
                f"In der Komponentenliste fehlen Pflichtspalten: {labels}.",
                "Komponenten",
                header_row + 1,
            )
        )
        return pd.DataFrame(columns=[*aliases, "source_row"])

    records: list[dict[str, Any]] = []
    relevant_cols = list(mapping.values())
    for row_index in range(header_row + 1, len(sheet.index)):
        if _row_is_empty(sheet, row_index, relevant_cols):
            continue

        record = {
            "name": _clean_text(sheet.iat[row_index, mapping["name"]]),
            "failure_rate": _to_float(sheet.iat[row_index, mapping["failure_rate"]]),
            "repair_rate": _to_float(sheet.iat[row_index, mapping["repair_rate"]]),
            "probability_c_pct": _to_float(sheet.iat[row_index, mapping["probability_c_pct"]]),
            "probability_i_pct": _to_float(sheet.iat[row_index, mapping["probability_i_pct"]]),
            "probability_au_pct": _to_float(sheet.iat[row_index, mapping["probability_au_pct"]]),
            "source_row": row_index + 1,
        }
        records.append(record)

    return pd.DataFrame(records, columns=[*aliases, "source_row"])


def _parse_processes(sheet: pd.DataFrame, issues: list[ImportIssue]) -> pd.DataFrame:
    """Liest die Prozesse aus der Excel-Datei ein und bereitet die Werte auf."""
    aliases = {
        "name": ["Name des Prozessschritts", "Prozessschritt", "Name"],
        "description": ["Beschreibung"],
        "sort_order": ["Position im Prozessablauf", "Position", "Reihenfolge"],
    }
    header_row, mapping = _find_header(sheet, aliases)
    if header_row is None:
        issues.append(
            ImportIssue("error", "Die Kopfzeile der Prozessliste wurde nicht erkannt.", "Prozesse")
        )
        return pd.DataFrame(columns=[*aliases, "source_row"])

    missing = [key for key in aliases if key not in mapping]
    if missing:
        issues.append(
            ImportIssue(
                "error",
                "In der Prozessliste fehlen Pflichtspalten: " + ", ".join(missing) + ".",
                "Prozesse",
                header_row + 1,
            )
        )
        return pd.DataFrame(columns=[*aliases, "source_row"])

    records: list[dict[str, Any]] = []
    relevant_cols = list(mapping.values())
    for row_index in range(header_row + 1, len(sheet.index)):
        if _row_is_empty(sheet, row_index, relevant_cols):
            continue
        records.append(
            {
                "name": _clean_text(sheet.iat[row_index, mapping["name"]]),
                "description": _clean_text(sheet.iat[row_index, mapping["description"]]),
                "sort_order": _to_float(sheet.iat[row_index, mapping["sort_order"]]),
                "source_row": row_index + 1,
            }
        )

    return pd.DataFrame(records, columns=[*aliases, "source_row"])


def _parse_modeling(sheet: pd.DataFrame, issues: list[ImportIssue]) -> pd.DataFrame:
    """Liest die Modellierung aus der Excel-Datei ein und bereitet die Werte auf."""
    aliases = {
        "process_ref": [
            "Prozessschritt",
            "Name des Prozessschritts",
            "ID Prozessschritt",
            "Prozess-ID",
        ],
        "element_type": [
            "Baustein (direkt/gewichtet/redundant)",
            "Baustein",
            "Typ",
        ],
        "block_name": [
            "Name des Blocks (bei gewichtet/redundant)",
            "Name des Blocks",
            "Blockname",
        ],
        "component_ref": [
            "Komponente des Blocks",
            "Komponente",
            "Name der Komponente",
        ],
        "weight_raw": [
            "Gewicht (bei gewichtet)",
            "Gewicht [%]",
            "Gewicht",
        ],
        "impact_a": ["Impact Av", "Impact A"],
        "impact_c": ["Impact Conf", "Impact C"],
        "impact_i": ["Impact Int", "Impact I"],
        "impact_au": ["Impact Au", "Impact Authenticity"],
    }
    header_row, mapping = _find_header(sheet, aliases)
    if header_row is None:
        issues.append(
            ImportIssue("error", "Die Kopfzeile der Modellierung wurde nicht erkannt.", "Modellierung")
        )
        return pd.DataFrame(columns=[*aliases, "source_row"])

    missing = [key for key in aliases if key not in mapping]
    if missing:
        issues.append(
            ImportIssue(
                "error",
                "In der Modellierung fehlen Pflichtspalten: " + ", ".join(missing) + ".",
                "Modellierung",
                header_row + 1,
            )
        )
        return pd.DataFrame(columns=[*aliases, "source_row"])

    records: list[dict[str, Any]] = []
    relevant_cols = list(mapping.values())
    for row_index in range(header_row + 1, len(sheet.index)):
        if _row_is_empty(sheet, row_index, relevant_cols):
            continue
        records.append(
            {
                "process_ref": _clean_text(sheet.iat[row_index, mapping["process_ref"]]),
                "element_type": _normalize_element_type(
                    _clean_text(sheet.iat[row_index, mapping["element_type"]])
                ),
                "block_name": _clean_text(sheet.iat[row_index, mapping["block_name"]]),
                "component_ref": _clean_text(sheet.iat[row_index, mapping["component_ref"]]),
                "weight_raw": _to_float(sheet.iat[row_index, mapping["weight_raw"]]),
                "impact_a": _to_float(sheet.iat[row_index, mapping["impact_a"]]),
                "impact_c": _to_float(sheet.iat[row_index, mapping["impact_c"]]),
                "impact_i": _to_float(sheet.iat[row_index, mapping["impact_i"]]),
                "impact_au": _to_float(sheet.iat[row_index, mapping["impact_au"]]),
                "source_row": row_index + 1,
            }
        )

    return pd.DataFrame(records, columns=[*aliases, "source_row"])


# Die Validierung sammelt alle blockierenden Fehler, bevor Projektdaten verändert werden.
def _validate_import_tables(
    *,
    business_name: str,
    components: pd.DataFrame,
    processes: pd.DataFrame,
    modeling: pd.DataFrame,
    issues: list[ImportIssue],
) -> None:
    """Prüft die Tabellen des Excel-Imports auf gültige und konsistente Werte."""
    if components.empty:
        issues.append(ImportIssue("warning", "Die Excel-Datei enthält keine Komponenten.", "Komponenten"))
    if processes.empty:
        issues.append(ImportIssue("warning", "Die Excel-Datei enthält keine Prozessschritte.", "Prozesse"))
    if modeling.empty:
        issues.append(ImportIssue("warning", "Die Excel-Datei enthält keine Modellierungszeilen.", "Modellierung"))

    _validate_component_rows(components, issues)
    _validate_process_rows(processes, issues)
    _validate_modeling_rows(modeling, issues)


def _validate_component_rows(components: pd.DataFrame, issues: list[ImportIssue]) -> None:
    """Prüft die Komponenten-Zeilen auf gültige und konsistente Werte."""
    seen_names: dict[str, int] = {}
    for _, row in components.iterrows():
        excel_row = int(row["source_row"])
        name = _clean_text(row["name"])
        if not name:
            issues.append(ImportIssue("error", "Name der Komponente fehlt.", "Komponenten", excel_row, "Komponente"))
        else:
            normalized = name.casefold()
            if normalized in seen_names:
                issues.append(
                    ImportIssue(
                        "error",
                        f"Komponente '{name}' ist mehrfach vorhanden (erste Zeile {seen_names[normalized]}).",
                        "Komponenten",
                        excel_row,
                        "Komponente",
                    )
                )
            else:
                seen_names[normalized] = excel_row

        failure_rate = row["failure_rate"]
        repair_rate = row["repair_rate"]
        if _is_missing_number(failure_rate) or float(failure_rate) < 0:
            issues.append(ImportIssue("error", "Ausfallrate λ muss eine Zahl ≥ 0 sein.", "Komponenten", excel_row, "λ [1/h]"))
        if _is_missing_number(repair_rate) or float(repair_rate) <= 0:
            issues.append(ImportIssue("error", "Wiederherstellungsrate μ muss eine Zahl > 0 sein.", "Komponenten", excel_row, "μ [1/h]"))

        for column, label in [
            ("probability_c_pct", "Confidentiality"),
            ("probability_i_pct", "Integrity"),
            ("probability_au_pct", "Authenticity"),
        ]:
            value = row[column]
            if _is_missing_number(value) or not 0 <= float(value) <= 100:
                issues.append(
                    ImportIssue(
                        "error",
                        f"{label} muss als Prozentwert zwischen 0 und 100 angegeben werden.",
                        "Komponenten",
                        excel_row,
                        {"Confidentiality": "Conf [%]", "Integrity": "Int [%]", "Authenticity": "Au [%]"}[label],
                    )
                )


def _validate_process_rows(processes: pd.DataFrame, issues: list[ImportIssue]) -> None:
    """Prüft die Prozess-Zeilen auf gültige und konsistente Werte."""
    seen_names: dict[str, int] = {}
    seen_positions: dict[int, int] = {}
    for _, row in processes.iterrows():
        excel_row = int(row["source_row"])
        name = _clean_text(row["name"])
        if not name:
            issues.append(ImportIssue("error", "Name des Prozessschritts fehlt.", "Prozesse", excel_row, "Prozessschritt"))
        else:
            normalized = name.casefold()
            if normalized in seen_names:
                issues.append(
                    ImportIssue(
                        "error",
                        f"Prozessschritt '{name}' ist mehrfach vorhanden (erste Zeile {seen_names[normalized]}).",
                        "Prozesse",
                        excel_row,
                        "Prozessschritt",
                    )
                )
            else:
                seen_names[normalized] = excel_row

        value = row["sort_order"]
        if _is_missing_number(value) or float(value) < 1 or not float(value).is_integer():
            issues.append(
                ImportIssue(
                    "error",
                    "Position im Prozessablauf muss eine positive ganze Zahl sein.",
                    "Prozesse",
                    excel_row,
                    "Position",
                )
            )
        else:
            position = int(value)
            if position in seen_positions:
                issues.append(
                    ImportIssue(
                        "error",
                        f"Position {position} ist mehrfach vergeben (erste Zeile {seen_positions[position]}).",
                        "Prozesse",
                        excel_row,
                        "Position",
                    )
                )
            else:
                seen_positions[position] = excel_row


def _validate_modeling_rows(modeling: pd.DataFrame, issues: list[ImportIssue]) -> None:
    """Prüft die Modellierungs-Zeilen auf gültige und konsistente Werte."""
    valid_types = {"direct", "weighted", "redundancy"}
    for _, row in modeling.iterrows():
        excel_row = int(row["source_row"])
        if not _clean_text(row["process_ref"]):
            issues.append(ImportIssue("error", "Prozessschritt fehlt.", "Modellierung", excel_row, "Prozess"))
        if row["element_type"] not in valid_types:
            issues.append(
                ImportIssue(
                    "error",
                    "Baustein muss 'direkt', 'gewichtet' oder 'redundant' sein.",
                    "Modellierung",
                    excel_row,
                    "Typ",
                )
            )
        if not _clean_text(row["component_ref"]):
            issues.append(ImportIssue("error", "Komponente fehlt.", "Modellierung", excel_row, "Komponente"))

        if row["element_type"] in {"weighted", "redundancy"} and not _clean_text(row["block_name"]):
            issues.append(
                ImportIssue(
                    "error",
                    "Für gewichtete und redundante Bausteine ist ein Blockname erforderlich.",
                    "Modellierung",
                    excel_row,
                    "Block",
                )
            )

        if row["element_type"] == "weighted" and _is_missing_number(row["weight_raw"]):
            issues.append(
                ImportIssue(
                    "error",
                    "Für einen gewichteten Baustein ist ein Gewicht erforderlich.",
                    "Modellierung",
                    excel_row,
                    "Gewicht [%]",
                )
            )

        for column, label in [
            ("impact_a", "Impact Av"),
            ("impact_c", "Impact Conf"),
            ("impact_i", "Impact Int"),
            ("impact_au", "Impact Au"),
        ]:
            value = row[column]
            if _is_missing_number(value) or float(value) < 0:
                issues.append(
                    ImportIssue(
                        "error",
                        f"{label} muss eine Zahl ≥ 0 sein.",
                        "Modellierung",
                        excel_row,
                        label,
                    )
                )

    if modeling.empty:
        return

    # Eine Komponente darf innerhalb eines Prozessschritts nur einmal verwendet werden.
    used: dict[tuple[str, str], int] = {}
    for _, row in modeling.iterrows():
        key = (_clean_text(row["process_ref"]).casefold(), _clean_text(row["component_ref"]).casefold())
        if not all(key):
            continue
        excel_row = int(row["source_row"])
        if key in used:
            issues.append(
                ImportIssue(
                    "error",
                    f"Die Komponente '{row['component_ref']}' wird im selben Prozess mehrfach verwendet (erste Zeile {used[key]}).",
                    "Modellierung",
                    excel_row,
                    "Komponente",
                )
            )
        else:
            used[key] = excel_row

    # Blockgruppen prüfen.
    blocks_only = modeling.loc[modeling["element_type"].isin(["weighted", "redundancy"])].copy()
    if blocks_only.empty:
        return

    blocks_only["_process_key"] = blocks_only["process_ref"].astype(str).str.strip().str.casefold()
    blocks_only["_block_key"] = blocks_only["block_name"].astype(str).str.strip().str.casefold()
    for (_, block_key), group in blocks_only.groupby(["_process_key", "_block_key"], sort=False):
        if not block_key:
            continue
        types = set(group["element_type"])
        first_row = int(group["source_row"].min())
        if len(types) != 1:
            issues.append(
                ImportIssue(
                    "error",
                    f"Block '{group.iloc[0]['block_name']}' verwendet unterschiedliche Bausteintypen.",
                    "Modellierung",
                    first_row,
                    "Typ",
                    tuple(int(value) for value in group["source_row"]),
                )
            )
            continue

        block_type = next(iter(types))
        if block_type == "weighted":
            if len(group) < 2:
                issues.append(
                    ImportIssue(
                        "error",
                        f"Gewichteter Block '{group.iloc[0]['block_name']}' benötigt mindestens zwei Komponenten.",
                        "Modellierung",
                        first_row,
                        "Block",
                    )
                )
            weights = [float(value) for value in group["weight_raw"] if not _is_missing_number(value)]
            if len(weights) == len(group):
                normalized = _normalize_weight_group(weights)
                if normalized is None:
                    issues.append(
                        ImportIssue(
                            "error",
                            f"Die Gewichte im Block '{group.iloc[0]['block_name']}' müssen zusammen 100 % (oder 1,0) ergeben.",
                            "Modellierung",
                            first_row,
                            "Gewicht [%]",
                            tuple(int(value) for value in group["source_row"]),
                        )
                    )
                elif any(value < 0 for value in normalized):
                    issues.append(
                        ImportIssue(
                            "error",
                            f"Gewichte im Block '{group.iloc[0]['block_name']}' dürfen nicht negativ sein.",
                            "Modellierung",
                            first_row,
                            "Gewicht [%]",
                            tuple(int(value) for value in group["source_row"]),
                        )
                    )

        elif block_type == "redundancy" and len(group) != 2:
            issues.append(
                ImportIssue(
                    "error",
                    f"Redundanzblock '{group.iloc[0]['block_name']}' benötigt in der aktuellen Version genau zwei Komponenten.",
                    "Modellierung",
                    first_row,
                    "Block",
                    tuple(int(value) for value in group["source_row"]),
                )
            )


def _validate_references_against_project(
    *,
    components: pd.DataFrame,
    processes: pd.DataFrame,
    modeling: pd.DataFrame,
    current: dict[str, Any],
    issues: list[ImportIssue],
) -> None:
    """Prüft die Referenzen gegenüber dem aktuellen Projekt auf gültige und konsistente Werte."""
    component_names = {
        _clean_text(name).casefold()
        for name in pd.concat(
            [current["tables"]["components"]["name"], components.get("name", pd.Series(dtype=object))],
            ignore_index=True,
        )
        if _clean_text(name)
    }
    component_ids = set(current["tables"]["components"]["component_id"].astype(str).str.casefold())

    process_names = {
        _clean_text(name).casefold()
        for name in pd.concat(
            [current["tables"]["processes"]["name"], processes.get("name", pd.Series(dtype=object))],
            ignore_index=True,
        )
        if _clean_text(name)
    }
    process_ids = set(current["tables"]["processes"]["process_id"].astype(str).str.casefold())

    for _, row in modeling.iterrows():
        excel_row = int(row["source_row"])
        process_ref = _clean_text(row["process_ref"])
        component_ref = _clean_text(row["component_ref"])

        if process_ref and process_ref.casefold() not in process_names and process_ref.casefold() not in process_ids:
            issues.append(
                ImportIssue(
                    "error",
                    f"Prozessschritt '{process_ref}' wurde weder in 'Prozesse' noch im aktuellen Projekt gefunden.",
                    "Modellierung",
                    excel_row,
                    "Prozess",
                )
            )
        if component_ref and component_ref.casefold() not in component_names and component_ref.casefold() not in component_ids:
            issues.append(
                ImportIssue(
                    "error",
                    f"Komponente '{component_ref}' wurde weder in 'Komponenten' noch im aktuellen Projekt gefunden.",
                    "Modellierung",
                    excel_row,
                    "Komponente",
                )
            )


# Der Import ergänzt oder aktualisiert vorhandene Daten; fehlende Excel-Zeilen werden nicht gelöscht.
def _build_merged_project(
    *,
    business_name: str,
    components: pd.DataFrame,
    processes: pd.DataFrame,
    modeling: pd.DataFrame,
    current: dict[str, Any],
    update_business_name: bool,
) -> tuple[dict[str, Any], dict[str, pd.DataFrame], dict[str, int], list[ImportIssue]]:
    """Erstellt das zusammengeführte Projekt aus den vorhandenen Modelldaten."""
    tables = {key: value.copy() for key, value in current["tables"].items()}
    warnings: list[ImportIssue] = []

    component_actions: list[dict[str, Any]] = []
    component_changed_cells: dict[int, set[str]] = {}
    process_actions: list[dict[str, Any]] = []
    process_changed_cells: dict[int, set[str]] = {}

    # Komponenten mergen.
    component_map_by_name = {
        _clean_text(row["name"]).casefold(): str(row["component_id"])
        for _, row in tables["components"].iterrows()
        if _clean_text(row["name"])
    }
    next_component_number = _next_number(tables["components"], "component_id", "K")

    for _, row in components.iterrows():
        name = _clean_text(row["name"])
        key = name.casefold()
        existing_id = component_map_by_name.get(key)
        if existing_id:
            component_id = existing_id
            mask = tables["components"]["component_id"].astype(str) == component_id
        else:
            component_id = f"K{next_component_number}"
            next_component_number += 1
            mask = pd.Series(False, index=tables["components"].index)
            component_map_by_name[key] = component_id

        failure_rate = float(row["failure_rate"])
        repair_rate = float(row["repair_rate"])
        probability_a = probability_of_unavailability(failure_rate, repair_rate)
        probability_c = float(row["probability_c_pct"]) / 100.0
        probability_i = float(row["probability_i_pct"]) / 100.0
        probability_au = float(row["probability_au_pct"]) / 100.0

        changed_columns: set[str] = set()
        if existing_id and mask.any():
            existing = tables["components"].loc[mask].iloc[0]
            comparisons = {
                "λ [1/h]": (existing["failure_rate"], failure_rate),
                "μ [1/h]": (existing["repair_rate"], repair_rate),
                "P_Av [%]": (float(existing["probability_a"]) * 100.0, probability_a * 100.0),
                "Conf [%]": (float(existing["probability_c"]) * 100.0, probability_c * 100.0),
                "Int [%]": (float(existing["probability_i"]) * 100.0, probability_i * 100.0),
                "Au [%]": (float(existing["probability_au"]) * 100.0, probability_au * 100.0),
            }
            changed_columns = {
                column
                for column, (old_value, new_value) in comparisons.items()
                if not _numbers_equal(old_value, new_value)
            }
            action = "Aktualisieren" if changed_columns else "Keine Änderung"
        else:
            action = "Neu"

        payload = {
            "component_id": component_id,
            "name": name,
            "failure_rate": failure_rate,
            "repair_rate": repair_rate,
            "probability_a": probability_a,
            "probability_c": probability_c,
            "probability_i": probability_i,
            "probability_au": probability_au,
            "direct_probability_c": probability_c,
            "direct_probability_i": probability_i,
            "direct_probability_au": probability_au,
        }
        if mask.any():
            for column, value in payload.items():
                tables["components"].loc[mask, column] = value
        else:
            tables["components"] = _append_rows(
                tables["components"], [payload], TABLE_SCHEMAS["components"]
            )

        preview_index = len(component_actions)
        component_actions.append(
            {
                "Aktion": action,
                "ID": component_id,
                "Komponente": name,
                "λ [1/h]": failure_rate,
                "μ [1/h]": repair_rate,
                "P_Av [%]": round(probability_a * 100.0, 6),
                "Conf [%]": float(row["probability_c_pct"]),
                "Int [%]": float(row["probability_i_pct"]),
                "Au [%]": float(row["probability_au_pct"]),
            }
        )
        if changed_columns:
            component_changed_cells[preview_index] = changed_columns

    # Prozesse mergen und nur bei tatsächlichen Änderungen als Aktualisierung markieren.
    process_map_by_name = {
        _clean_text(row["name"]).casefold(): str(row["process_id"])
        for _, row in tables["processes"].iterrows()
        if _clean_text(row["name"])
    }
    next_process_number = _next_number(tables["processes"], "process_id", "P")
    imported_process_positions: list[tuple[int, str]] = []

    for _, row in processes.sort_values("sort_order").iterrows():
        name = _clean_text(row["name"])
        description = _clean_text(row["description"])
        excel_position = int(row["sort_order"])
        key = name.casefold()
        existing_id = process_map_by_name.get(key)
        changed_columns: set[str] = set()

        if existing_id:
            process_id = existing_id
            mask = tables["processes"]["process_id"].astype(str) == process_id
            existing = tables["processes"].loc[mask].iloc[0]
            if _clean_text(existing["description"]) != description:
                changed_columns.add("Beschreibung")
            if not _numbers_equal(existing["sort_order"], excel_position):
                changed_columns.add("Position")
            action = "Aktualisieren" if changed_columns else "Keine Änderung"
            tables["processes"].loc[mask, "name"] = name
            tables["processes"].loc[mask, "description"] = description
        else:
            process_id = f"P{next_process_number}"
            next_process_number += 1
            action = "Neu"
            process_map_by_name[key] = process_id
            tables["processes"] = _append_rows(
                tables["processes"],
                [
                    {
                        "process_id": process_id,
                        "name": name,
                        "description": description,
                        "sort_order": len(tables["processes"]) + 1,
                    }
                ],
                TABLE_SCHEMAS["processes"],
            )

        imported_process_positions.append((excel_position, process_id))
        preview_index = len(process_actions)
        process_actions.append(
            {
                "Aktion": action,
                "ID": process_id,
                "Prozessschritt": name,
                "Beschreibung": description,
                "Position": excel_position,
            }
        )
        if changed_columns:
            process_changed_cells[preview_index] = changed_columns

    _apply_imported_process_positions(tables["processes"], imported_process_positions)

    # Referenzmaps nach dem Merge (Name und Tool-ID möglich).
    component_ref_map = _reference_map(tables["components"], "component_id", "name")
    process_ref_map = _reference_map(tables["processes"], "process_id", "name")

    model_process_ids = {
        process_ref_map[_clean_text(value).casefold()]
        for value in modeling.get("process_ref", pd.Series(dtype=object))
        if _clean_text(value) and _clean_text(value).casefold() in process_ref_map
    }

    # Modellierung nicht-destruktiv mergen. Einträge, die in Excel fehlen,
    # bleiben bestehen. Damit kann der Excel-Import ergänzen und aktualisieren,
    # aber niemals Modellierungsdaten löschen.
    original_direct = tables["direct_usages"].copy()
    original_blocks = tables["blocks"].copy()
    original_members = tables["block_members"].copy()

    original_direct_by_key = {
        (str(row["process_id"]), str(row["component_id"])): row
        for _, row in original_direct.iterrows()
    }
    reusable_usage_ids = {
        key: str(row["usage_id"])
        for key, row in original_direct_by_key.items()
    }
    original_blocks_by_key = {
        (
            str(row["process_id"]),
            str(row["block_type"]),
            _clean_text(row["name"]).casefold(),
        ): row
        for _, row in original_blocks.iterrows()
    }
    reusable_block_ids = {
        key: str(row["block_id"])
        for key, row in original_blocks_by_key.items()
    }
    original_members_by_key = {
        (str(row["block_id"]), str(row["component_id"])): row
        for _, row in original_members.iterrows()
    }

    # Blocknamen sind im Tool global eindeutig. Ein bestehender Name darf nur
    # dann erneut verwendet werden, wenn genau derselbe Block aktualisiert wird.
    existing_block_name_to_id = {
        _clean_text(row["name"]).casefold(): str(row["block_id"])
        for _, row in original_blocks.iterrows()
        if _clean_text(row["name"])
    }
    imported_block_name_to_id: dict[str, str] = {}

    next_usage_number = _next_number(original_direct, "usage_id", "U")
    next_block_number = _next_number(original_blocks, "block_id", "Z")

    model_rows: list[dict[str, Any]] = []
    model_changed_cells: dict[int, set[str]] = {}

    normalized_modeling = modeling.copy()
    if not normalized_modeling.empty:
        normalized_modeling["process_id"] = normalized_modeling["process_ref"].map(
            lambda value: process_ref_map[_clean_text(value).casefold()]
        )
        normalized_modeling["component_id"] = normalized_modeling["component_ref"].map(
            lambda value: component_ref_map[_clean_text(value).casefold()]
        )

        duplicates = normalized_modeling.duplicated(
            subset=["process_id", "component_id"],
            keep=False,
        )
        if duplicates.any():
            row = normalized_modeling.loc[duplicates].sort_values("source_row").iloc[0]
            raise ValueError(
                f"Die Komponente '{row['component_ref']}' wird im Prozess "
                f"'{row['process_ref']}' mehrfach verwendet."
            )

    # Die in Excel aufgeführten Elemente bestimmen innerhalb des jeweiligen
    # Prozesses ihre Reihenfolge. Bereits vorhandene, aber in Excel fehlende
    # Elemente werden anschließend in ihrer bisherigen Reihenfolge angehängt.
    for process_id in sorted(
        model_process_ids,
        key=lambda pid: _process_sort_order(tables["processes"], pid),
    ):
        process_rows = normalized_modeling.loc[
            normalized_modeling["process_id"].astype(str) == process_id
        ].sort_values("source_row")

        original_elements: list[tuple[int, str, str]] = []
        for _, usage in original_direct.loc[
            original_direct["process_id"].astype(str) == process_id
        ].iterrows():
            original_elements.append(
                (int(usage["sequence_order"]), "direct", str(usage["usage_id"]))
            )
        for _, block in original_blocks.loc[
            original_blocks["process_id"].astype(str) == process_id
        ].iterrows():
            original_elements.append(
                (int(block["sequence_order"]), "block", str(block["block_id"]))
            )
        original_elements.sort(key=lambda item: item[0])

        elements: list[dict[str, Any]] = []
        seen_blocks: set[tuple[str, str]] = set()
        for _, row in process_rows.iterrows():
            element_type = str(row["element_type"])
            if element_type == "direct":
                elements.append(
                    {
                        "kind": "direct",
                        "source_row": int(row["source_row"]),
                        "rows": pd.DataFrame([row]),
                    }
                )
            else:
                key = (element_type, _clean_text(row["block_name"]).casefold())
                if key in seen_blocks:
                    continue
                seen_blocks.add(key)
                group = process_rows.loc[
                    (process_rows["element_type"].astype(str) == element_type)
                    & (
                        process_rows["block_name"].astype(str).str.strip().str.casefold()
                        == key[1]
                    )
                ].copy()
                elements.append(
                    {
                        "kind": element_type,
                        "source_row": int(group["source_row"].min()),
                        "rows": group,
                    }
                )

        elements.sort(key=lambda item: item["source_row"])
        imported_elements: list[tuple[str, str]] = []

        for sequence_order, element in enumerate(elements, start=1):
            if element["kind"] == "direct":
                row = element["rows"].iloc[0]
                component_id = str(row["component_id"])
                existing_key = (process_id, component_id)
                existing = original_direct_by_key.get(existing_key)
                usage_id = reusable_usage_ids.get(existing_key)
                if not usage_id:
                    usage_id = f"U{next_usage_number}"
                    next_usage_number += 1

                payload = {
                    "usage_id": usage_id,
                    "process_id": process_id,
                    "component_id": component_id,
                    "sequence_order": sequence_order,
                    "impact_a": float(row["impact_a"]),
                    "impact_c": float(row["impact_c"]),
                    "impact_i": float(row["impact_i"]),
                    "impact_au": float(row["impact_au"]),
                }

                changed_columns: set[str] = set()
                if existing is not None:
                    comparisons = {
                        "Reihenfolge": (existing["sequence_order"], sequence_order),
                        "Impact Av": (existing["impact_a"], payload["impact_a"]),
                        "Impact Conf": (existing["impact_c"], payload["impact_c"]),
                        "Impact Int": (existing["impact_i"], payload["impact_i"]),
                        "Impact Au": (existing["impact_au"], payload["impact_au"]),
                    }
                    changed_columns = {
                        column
                        for column, (old_value, new_value) in comparisons.items()
                        if not _numbers_equal(old_value, new_value)
                    }
                    action = "Aktualisieren" if changed_columns else "Keine Änderung"
                    mask = tables["direct_usages"]["usage_id"].astype(str) == usage_id
                    for column, value in payload.items():
                        tables["direct_usages"].loc[mask, column] = value
                else:
                    action = "Neu"
                    tables["direct_usages"] = _append_rows(
                        tables["direct_usages"], [payload], TABLE_SCHEMAS["direct_usages"]
                    )

                imported_elements.append(("direct", usage_id))
                preview_index = len(model_rows)
                model_rows.append(
                    {
                        "Aktion": action,
                        "Prozess": _process_name(tables["processes"], process_id),
                        "Typ": "direkt",
                        "Block": "",
                        "Komponente": _component_name(tables["components"], component_id),
                        "Reihenfolge": sequence_order,
                        "Gewicht [%]": None,
                        "Impact Av": payload["impact_a"],
                        "Impact Conf": payload["impact_c"],
                        "Impact Int": payload["impact_i"],
                        "Impact Au": payload["impact_au"],
                        "Tool-ID": usage_id,
                    }
                )
                if changed_columns:
                    model_changed_cells[preview_index] = changed_columns
                continue

            group = element["rows"]
            block_type = "weighted" if element["kind"] == "weighted" else "redundancy"
            block_name = _clean_text(group.iloc[0]["block_name"])
            block_name_key = block_name.casefold()
            reuse_key = (process_id, block_type, block_name_key)
            existing_block = original_blocks_by_key.get(reuse_key)
            block_id = reusable_block_ids.get(reuse_key)

            existing_name_id = existing_block_name_to_id.get(block_name_key)
            if existing_name_id and existing_name_id != block_id:
                raise ValueError(
                    f"Der Z-Blockname '{block_name}' ist bereits in einem anderen Prozess vergeben. "
                    "Z-Blocknamen müssen im Tool eindeutig sein."
                )
            imported_name_id = imported_block_name_to_id.get(block_name_key)
            if imported_name_id and imported_name_id != block_id:
                raise ValueError(
                    f"Der Z-Blockname '{block_name}' wird in der Excel-Datei mehrfach verwendet. "
                    "Z-Blocknamen müssen im Tool eindeutig sein."
                )

            if not block_id:
                block_id = f"Z{next_block_number}"
                next_block_number += 1
            imported_block_name_to_id[block_name_key] = block_id

            block_payload = {
                "block_id": block_id,
                "process_id": process_id,
                "name": block_name,
                "block_type": block_type,
                "sequence_order": sequence_order,
            }
            if existing_block is not None:
                mask = tables["blocks"]["block_id"].astype(str) == block_id
                for column, value in block_payload.items():
                    tables["blocks"].loc[mask, column] = value
            else:
                tables["blocks"] = _append_rows(
                    tables["blocks"], [block_payload], TABLE_SCHEMAS["blocks"]
                )

            imported_elements.append(("block", block_id))

            weights: list[float | None]
            if block_type == "weighted":
                raw_weights = [float(value) for value in group["weight_raw"]]
                normalized_weights = _normalize_weight_group(raw_weights)
                if normalized_weights is None:
                    raise ValueError(
                        f"Die Gewichte im Block '{block_name}' ergeben nicht 100 %."
                    )
                weights = normalized_weights
            else:
                weights = [None] * len(group)

            for (_, row), weight in zip(group.iterrows(), weights):
                component_id = str(row["component_id"])
                member_payload = {
                    "block_id": block_id,
                    "process_id": process_id,
                    "component_id": component_id,
                    "weight": weight,
                    "impact_a": float(row["impact_a"]),
                    "impact_c": float(row["impact_c"]),
                    "impact_i": float(row["impact_i"]),
                    "impact_au": float(row["impact_au"]),
                }

                existing_member = original_members_by_key.get((block_id, component_id))
                changed_columns: set[str] = set()
                if existing_block is not None and existing_member is not None:
                    comparisons = {
                        "Reihenfolge": (existing_block["sequence_order"], sequence_order),
                        "Impact Av": (existing_member["impact_a"], member_payload["impact_a"]),
                        "Impact Conf": (existing_member["impact_c"], member_payload["impact_c"]),
                        "Impact Int": (existing_member["impact_i"], member_payload["impact_i"]),
                        "Impact Au": (existing_member["impact_au"], member_payload["impact_au"]),
                    }
                    if block_type == "weighted":
                        comparisons["Gewicht [%]"] = (
                            float(existing_member["weight"]) * 100.0,
                            float(weight) * 100.0,
                        )
                    changed_columns = {
                        column
                        for column, (old_value, new_value) in comparisons.items()
                        if not _numbers_equal(old_value, new_value)
                    }
                    action = "Aktualisieren" if changed_columns else "Keine Änderung"
                    mask = (
                        (tables["block_members"]["block_id"].astype(str) == block_id)
                        & (tables["block_members"]["component_id"].astype(str) == component_id)
                    )
                    for column, value in member_payload.items():
                        tables["block_members"].loc[mask, column] = value
                else:
                    action = "Neu"
                    tables["block_members"] = _append_rows(
                        tables["block_members"], [member_payload], TABLE_SCHEMAS["block_members"]
                    )

                preview_index = len(model_rows)
                model_rows.append(
                    {
                        "Aktion": action,
                        "Prozess": _process_name(tables["processes"], process_id),
                        "Typ": "gewichtet" if block_type == "weighted" else "redundant",
                        "Block": block_name,
                        "Komponente": _component_name(tables["components"], component_id),
                        "Reihenfolge": sequence_order,
                        "Gewicht [%]": None if weight is None else float(weight) * 100.0,
                        "Impact Av": member_payload["impact_a"],
                        "Impact Conf": member_payload["impact_c"],
                        "Impact Int": member_payload["impact_i"],
                        "Impact Au": member_payload["impact_au"],
                        "Tool-ID": block_id,
                    }
                )
                if changed_columns:
                    model_changed_cells[preview_index] = changed_columns

        imported_set = set(imported_elements)
        preserved_elements = [
            (kind, element_id)
            for _, kind, element_id in original_elements
            if (kind, element_id) not in imported_set
        ]
        final_elements = [*imported_elements, *preserved_elements]
        for final_order, (kind, element_id) in enumerate(final_elements, start=1):
            if kind == "direct":
                mask = tables["direct_usages"]["usage_id"].astype(str) == element_id
                tables["direct_usages"].loc[mask, "sequence_order"] = final_order
            else:
                mask = tables["blocks"]["block_id"].astype(str) == element_id
                tables["blocks"].loc[mask, "sequence_order"] = final_order

    # Numerische Spalten auf saubere Typen bringen.
    if not tables["processes"].empty:
        tables["processes"]["sort_order"] = pd.to_numeric(
            tables["processes"]["sort_order"], errors="raise"
        ).astype(int)
    for key in ["direct_usages", "blocks"]:
        if not tables[key].empty:
            tables[key]["sequence_order"] = pd.to_numeric(
                tables[key]["sequence_order"], errors="raise"
            ).astype(int)

    result_business_name = _clean_text(current["business_name"])
    if business_name:
        if update_business_name or not result_business_name:
            result_business_name = business_name
        elif business_name.casefold() != result_business_name.casefold():
            warnings.append(
                ImportIssue(
                    "warning",
                    f"Das Excel-Businessobjekt '{business_name}' unterscheidet sich vom geöffneten Projekt "
                    f"'{result_business_name}'. Der aktuelle Projektname bleibt erhalten.",
                    "Übersicht",
                    3,
                )
            )
    elif not result_business_name:
        raise ValueError(
            "Der Name des Businessobjekts fehlt sowohl im geöffneten Projekt als auch in der Excel-Datei."
        )

    raw_merged_project = {
        "format_version": PROJECT_FORMAT_VERSION,
        "business_name": _clean_text(result_business_name),
        "tables": {
            key: _records_without_nan(tables[key][TABLE_SCHEMAS[key]].reset_index(drop=True))
            for key in TABLE_SCHEMAS
        },
    }
    # Dieselbe zentrale Projektvalidierung verwenden wie beim JSON-Import. So ist
    # bereits die Vorschau garantiert mit dem übrigen Tool-Datenmodell kompatibel.
    merged_project = normalize_and_validate_project(raw_merged_project)

    summary = {
        "components_new": sum(1 for item in component_actions if item["Aktion"] == "Neu"),
        "components_updated": sum(1 for item in component_actions if item["Aktion"] == "Aktualisieren"),
        "components_unchanged": sum(1 for item in component_actions if item["Aktion"] == "Keine Änderung"),
        "processes_new": sum(1 for item in process_actions if item["Aktion"] == "Neu"),
        "processes_updated": sum(1 for item in process_actions if item["Aktion"] == "Aktualisieren"),
        "processes_unchanged": sum(1 for item in process_actions if item["Aktion"] == "Keine Änderung"),
        "modeling_new": sum(1 for item in model_rows if item["Aktion"] == "Neu"),
        "modeling_updated": sum(1 for item in model_rows if item["Aktion"] == "Aktualisieren"),
        "modeling_unchanged": sum(1 for item in model_rows if item["Aktion"] == "Keine Änderung"),
        "modeled_processes": len(model_process_ids),
        "direct_usages": len(
            tables["direct_usages"].loc[
                tables["direct_usages"]["process_id"].astype(str).isin(model_process_ids)
            ]
        ),
        "blocks": len(
            tables["blocks"].loc[
                tables["blocks"]["process_id"].astype(str).isin(model_process_ids)
            ]
        ),
        "block_members": len(
            tables["block_members"].loc[
                tables["block_members"]["process_id"].astype(str).isin(model_process_ids)
            ]
        ),
    }

    components_preview = pd.DataFrame(component_actions)
    components_preview.attrs["changed_cells"] = _serialize_cell_map(component_changed_cells)
    processes_preview = pd.DataFrame(process_actions)
    processes_preview.attrs["changed_cells"] = _serialize_cell_map(process_changed_cells)
    modeling_preview = pd.DataFrame(model_rows)
    modeling_preview.attrs["changed_cells"] = _serialize_cell_map(model_changed_cells)
    previews = {
        "components": components_preview,
        "processes": processes_preview,
        "modeling": modeling_preview,
    }
    return merged_project, previews, summary, warnings

def _numbers_equal(left: Any, right: Any) -> bool:
    """Vergleicht Importwerte robust gegen kleine Excel-/Float-Rundungsabweichungen."""
    try:
        return math.isclose(float(left), float(right), rel_tol=1e-10, abs_tol=1e-12)
    except (TypeError, ValueError):
        return left == right


def _normalize_current_project(project: dict[str, Any]) -> dict[str, Any]:
    """Vereinheitlicht das aktuelle Projekt für die weitere Verarbeitung."""
    tables = project.get("tables", {}) if isinstance(project, dict) else {}
    normalized_tables: dict[str, pd.DataFrame] = {}
    for key, columns in TABLE_SCHEMAS.items():
        value = tables.get(key, [])
        if isinstance(value, pd.DataFrame):
            df = value.copy()
        else:
            df = pd.DataFrame(value)
        for column in columns:
            if column not in df.columns:
                df[column] = pd.NA
        normalized_tables[key] = df[columns].copy().reset_index(drop=True)

    return {
        "format_version": project.get("format_version", PROJECT_FORMAT_VERSION),
        "business_name": _clean_text(project.get("business_name", "")),
        "tables": normalized_tables,
    }


def _apply_imported_process_positions(
    processes: pd.DataFrame,
    imported_positions: list[tuple[int, str]],
) -> None:
    """Übernimmt die importierten Prozesspositionen in den aktuellen Zustand."""
    if processes.empty:
        return

    ordered = processes.sort_values("sort_order").reset_index(drop=True)
    imported_ids = {process_id for _, process_id in imported_positions}
    final_ids = [
        str(process_id)
        for process_id in ordered["process_id"].astype(str)
        if str(process_id) not in imported_ids
    ]

    for target_position, process_id in sorted(imported_positions, key=lambda item: item[0]):
        if process_id in final_ids:
            final_ids.remove(process_id)
        insert_at = max(0, min(int(target_position) - 1, len(final_ids)))
        final_ids.insert(insert_at, process_id)

    order_map = {process_id: index + 1 for index, process_id in enumerate(final_ids)}
    processes["sort_order"] = processes["process_id"].astype(str).map(order_map).astype(int)
    processes.sort_values("sort_order", inplace=True)
    processes.reset_index(drop=True, inplace=True)


def _reference_map(dataframe: pd.DataFrame, id_column: str, name_column: str) -> dict[str, str]:
    """Erstellt eine Zuordnung zwischen Namen und Tool-IDs."""
    result: dict[str, str] = {}
    for _, row in dataframe.iterrows():
        item_id = _clean_text(row[id_column])
        name = _clean_text(row[name_column])
        if item_id:
            result[item_id.casefold()] = item_id
        if name:
            result[name.casefold()] = item_id
    return result


def _next_number(dataframe: pd.DataFrame, column: str, prefix: str) -> int:
    """Ermittelt den nächsten Wert für einen Zahlenwert."""
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$", re.IGNORECASE)
    numbers: list[int] = []
    if column in dataframe.columns:
        for value in dataframe[column].dropna().astype(str):
            match = pattern.match(value.strip())
            if match:
                numbers.append(int(match.group(1)))
    return max(numbers, default=0) + 1


def _normalize_weight_group(values: list[float]) -> list[float] | None:
    """Vereinheitlicht die Gewichte eines Blocks für die weitere Verarbeitung."""
    if any(not math.isfinite(value) or value < 0 for value in values):
        return None
    total = sum(values)
    if abs(total - 100.0) <= 1e-6:
        return [value / 100.0 for value in values]
    if abs(total - 1.0) <= 1e-6:
        return list(values)
    return None


def _process_name(processes: pd.DataFrame, process_id: str) -> str:
    """Verarbeitet Name."""
    rows = processes.loc[processes["process_id"].astype(str) == str(process_id)]
    return _clean_text(rows.iloc[0]["name"]) if not rows.empty else process_id


def _component_name(components: pd.DataFrame, component_id: str) -> str:
    """Verarbeitet Name einer Komponente."""
    rows = components.loc[components["component_id"].astype(str) == str(component_id)]
    return _clean_text(rows.iloc[0]["name"]) if not rows.empty else component_id


def _process_sort_order(processes: pd.DataFrame, process_id: str) -> int:
    """Liefert die Sortierposition eines Prozesses."""
    rows = processes.loc[processes["process_id"].astype(str) == str(process_id)]
    if rows.empty:
        return 10**9
    return int(rows.iloc[0]["sort_order"])


def _append_rows(
    dataframe: pd.DataFrame,
    rows: list[dict[str, Any]],
    columns: list[str],
) -> pd.DataFrame:
    """Fügt die Tabellenzeilen zur bestehenden Sammlung hinzu."""
    if not rows:
        return dataframe[columns].copy().reset_index(drop=True)
    existing = dataframe[columns].to_dict(orient="records") if not dataframe.empty else []
    return pd.DataFrame([*existing, *rows], columns=columns).reset_index(drop=True)


def _records_without_nan(dataframe: pd.DataFrame) -> list[dict[str, Any]]:
    """Wandelt Tabellenzeilen in Datensätze um und entfernt leere NaN-Werte."""
    clean = dataframe.copy().astype(object).where(pd.notna(dataframe), None)
    return clean.to_dict(orient="records")


def _basic_component_preview(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Erstellt die einfache Vorschau der eingelesenen Komponenten."""
    if dataframe.empty:
        return pd.DataFrame()
    return dataframe[["name", "failure_rate", "repair_rate", "probability_c_pct", "probability_i_pct", "probability_au_pct"]].rename(
        columns={
            "name": "Komponente",
            "failure_rate": "λ [1/h]",
            "repair_rate": "μ [1/h]",
            "probability_c_pct": "Conf [%]",
            "probability_i_pct": "Int [%]",
            "probability_au_pct": "Au [%]",
        }
    )


def _basic_process_preview(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Erstellt die einfache Vorschau der eingelesenen Prozesse."""
    if dataframe.empty:
        return pd.DataFrame()
    return dataframe[["name", "description", "sort_order"]].rename(
        columns={
            "name": "Prozessschritt",
            "description": "Beschreibung",
            "sort_order": "Position",
        }
    )


def _basic_modeling_preview(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Erstellt die einfache Vorschau der eingelesenen Modellierung."""
    if dataframe.empty:
        return pd.DataFrame()
    display = dataframe[[
        "process_ref",
        "element_type",
        "block_name",
        "component_ref",
        "weight_raw",
        "impact_a",
        "impact_c",
        "impact_i",
        "impact_au",
    ]].copy()
    display["element_type"] = display["element_type"].map(
        {"direct": "direkt", "weighted": "gewichtet", "redundancy": "redundant"}
    ).fillna(display["element_type"])
    return display.rename(
        columns={
            "process_ref": "Prozess",
            "element_type": "Typ",
            "block_name": "Block",
            "component_ref": "Komponente",
            "weight_raw": "Gewicht [%]",
            "impact_a": "Impact Av",
            "impact_c": "Impact Conf",
            "impact_i": "Impact Int",
            "impact_au": "Impact Au",
        }
    )


def _attach_invalid_cells(
    preview: pd.DataFrame,
    source: pd.DataFrame,
    issues: list[ImportIssue],
    sheet_name: str,
) -> None:
    """Hinterlegt blockierende Excel-Fehler zellgenau für die UI-Vorschau."""
    if preview.empty or source.empty:
        return

    source_row_to_position = {
        int(row["source_row"]): position
        for position, (_, row) in enumerate(source.reset_index(drop=True).iterrows())
        if not _is_missing_number(row.get("source_row"))
    }
    invalid_cells: dict[int, set[str]] = {}
    for issue in issues:
        if issue.severity != "error" or issue.sheet != sheet_name or not issue.column:
            continue
        rows = issue.related_rows or ((issue.row,) if issue.row is not None else ())
        for excel_row in rows:
            position = source_row_to_position.get(int(excel_row))
            if position is None or issue.column not in preview.columns:
                continue
            invalid_cells.setdefault(position, set()).add(issue.column)

    if invalid_cells:
        preview.attrs["invalid_cells"] = _serialize_cell_map(invalid_cells)


def _serialize_cell_map(cell_map: dict[int, set[str]]) -> dict[int, list[str]]:
    """Konvertiert Zellmarkierungen in JSON-kompatible DataFrame-Metadaten.

    Streamlit serialisiert ``DataFrame.attrs`` beim Rendern. Python-``set``-
    Objekte sind dabei nicht JSON-kompatibel und erzeugen eine Warnung in der
    Konsole. Für die Darstellung genügt eine sortierte Liste der Spaltennamen.
    """
    return {int(row): sorted(columns) for row, columns in cell_map.items()}


def _find_header(
    sheet: pd.DataFrame,
    aliases: dict[str, list[str]],
) -> tuple[int | None, dict[str, int]]:
    """Sucht die erwartete Kopfzeile in einem Excel-Blatt."""
    normalized_aliases = {
        key: {_normalize_label(alias) for alias in values}
        for key, values in aliases.items()
    }
    best_row: int | None = None
    best_mapping: dict[str, int] = {}

    max_rows = min(len(sheet.index), 12)
    for row_index in range(max_rows):
        mapping: dict[str, int] = {}
        for col_index in range(len(sheet.columns)):
            label = _normalize_label(sheet.iat[row_index, col_index])
            if not label:
                continue
            for key, candidates in normalized_aliases.items():
                if key not in mapping and label in candidates:
                    mapping[key] = col_index
                    break
        if len(mapping) > len(best_mapping):
            best_row = row_index
            best_mapping = mapping
        if len(mapping) == len(aliases):
            return row_index, mapping

    return best_row, best_mapping


def _row_is_empty(sheet: pd.DataFrame, row_index: int, columns: list[int]) -> bool:
    """Prüft, ob eine eingelesene Excel-Zeile vollständig leer ist."""
    return all(not _clean_text(sheet.iat[row_index, col]) for col in columns)


def _normalize_element_type(value: str) -> str:
    """Vereinheitlicht den Bausteintyp für die weitere Verarbeitung."""
    normalized = _normalize_label(value)
    if normalized in {"direkt", "direct", "direkte komponente"}:
        return "direct"
    if normalized in {
        "gewichtet",
        "weighted",
        "gewichteter anteil",
        "gewichteter block",
    }:
        return "weighted"
    if normalized in {
        "redundant",
        "redundanz",
        "redundancy",
        "redundanzblock",
    }:
        return "redundancy"
    return normalized


def _normalize_label(value: Any) -> str:
    """Normalisiert einen Textwert für einen robusten Namensvergleich."""
    text = _clean_text(value)
    text = re.sub(r"\s+", " ", text)
    return text.casefold()


def _clean_text(value: Any) -> str:
    """Bereinigt einen eingelesenen Textwert und vereinheitlicht leere Werte."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _to_float(value: Any) -> float | None:
    """Konvertiert einen Zahlenwert in das benötigte Format."""
    if value is None:
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)) and not pd.isna(value):
        return float(value)

    text = _clean_text(value)
    if not text:
        return None
    text = text.replace("\u00a0", " ").replace(" ", "").replace("€", "").replace("%", "")

    # Deutsche Tausender-/Dezimalschreibweise robust behandeln.
    if re.fullmatch(r"[-+]?\d{1,3}(\.\d{3})+(,\d+)?", text):
        text = text.replace(".", "").replace(",", ".")
    elif "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")

    try:
        return float(text)
    except ValueError:
        return None


def _is_missing_number(value: Any) -> bool:
    """Prüft, ob ein Zahlenwert fehlt oder nicht verwertbar ist."""
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return True
