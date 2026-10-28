"""Importiert, exportiert und validiert vollständige Projekte im JSON-Format.

Autor: Udo Schmidt
"""

from __future__ import annotations

import json
import re
from typing import Any

import pandas as pd
import streamlit as st

from core.state import (
    BLOCK_COLUMNS,
    BLOCK_MEMBER_COLUMNS,
    COMPONENT_COLUMNS,
    DIRECT_USAGE_COLUMNS,
    PROCESS_COLUMNS,
    TECHNICAL_DECOMPOSITION_COLUMNS,
    TECHNICAL_MEMBER_COLUMNS,
)

# Version 1 bleibt bewusst bestehen. Die neuen sequence_order-Felder sind
# rückwärtskompatible optionale Felder und werden bei älteren Projekten ergänzt.
PROJECT_FORMAT_VERSION = 1

TABLE_SCHEMAS = {
    "components": COMPONENT_COLUMNS,
    "processes": PROCESS_COLUMNS,
    "direct_usages": DIRECT_USAGE_COLUMNS,
    "blocks": BLOCK_COLUMNS,
    "block_members": BLOCK_MEMBER_COLUMNS,
    "technical_decompositions": TECHNICAL_DECOMPOSITION_COLUMNS,
    "technical_members": TECHNICAL_MEMBER_COLUMNS,
}

OPTIONAL_COLUMNS_WITH_DEFAULTS = {
    "components": {
        "direct_probability_c": pd.NA,
        "direct_probability_i": pd.NA,
        "direct_probability_au": pd.NA,
        "probability_mode": "direct",
    },
    "direct_usages": {"sequence_order": pd.NA},
    "blocks": {"sequence_order": pd.NA},
    "technical_decompositions": {},
    "technical_members": {},
}

NUMERIC_COLUMNS = {
    "components": [
        "failure_rate",
        "repair_rate",
        "probability_a",
        "probability_c",
        "probability_i",
        "probability_au",
        "direct_probability_c",
        "direct_probability_i",
        "direct_probability_au",
    ],
    "processes": ["sort_order"],
    "direct_usages": ["sequence_order", "impact_a", "impact_c", "impact_i", "impact_au"],
    "blocks": ["sequence_order"],
    "block_members": ["weight", "impact_a", "impact_c", "impact_i", "impact_au"],
    "technical_decompositions": [],
    "technical_members": ["weight", "sort_order"],
}

STRING_COLUMNS = {
    "components": ["component_id", "name", "probability_mode"],
    "processes": ["process_id", "name", "description"],
    "direct_usages": ["usage_id", "process_id", "component_id"],
    "blocks": ["block_id", "process_id", "name", "block_type"],
    "block_members": ["block_id", "process_id", "component_id"],
    "technical_decompositions": ["parent_component_id", "relation_type"],
    "technical_members": ["parent_component_id", "child_component_id"],
}

def export_project_json() -> bytes:
    """Erzeugt das Projekt im JSON-Format für den Export."""
    project = project_from_session_state()
    return json.dumps(project, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")

def import_project_json(data: bytes) -> dict[str, Any]:
    """Liest das Projekt im JSON-Format ein und übernimmt die enthaltenen Daten."""
    try:
        project = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Die JSON-Datei konnte nicht gelesen werden.") from exc
    return normalize_and_validate_project(project)

def project_from_session_state() -> dict[str, Any]:
    """Baut aus dem aktuellen Session-State ein vollständiges Projektobjekt auf."""
    tables = {
        key: st.session_state[key].copy()
        for key in TABLE_SCHEMAS
    }
    _normalize_availability_probabilities(tables)
    return {
        "format_version": PROJECT_FORMAT_VERSION,
        "business_name": str(st.session_state.business_name),
        "tables": {
            key: _records_without_nan(tables[key])
            for key in TABLE_SCHEMAS
        },
    }

def apply_project_to_session_state(project: dict[str, Any]) -> None:
    """Übernimmt ein geladenes Projekt in den aktuellen Session-State."""
    tables = project.get("tables", {}) if isinstance(project, dict) else {}
    already_normalized = all(
        isinstance(tables.get(key), pd.DataFrame)
        for key in TABLE_SCHEMAS
    )

    normalized = project if already_normalized else normalize_and_validate_project(project)
    if already_normalized:
        normalized_tables = _ensure_optional_columns(normalized["tables"])
        _normalize_availability_probabilities(normalized_tables)
        _normalize_technical_probabilities(normalized_tables)
        _normalize_model_sequences(normalized_tables)
        _validate_references(normalized_tables)
        _validate_business_rules(normalized_tables)
        normalized = {**normalized, "tables": normalized_tables}

    st.session_state.business_name = str(normalized.get("business_name", ""))
    for key in TABLE_SCHEMAS:
        st.session_state[key] = normalized["tables"][key].copy()

def normalize_and_validate_project(project: dict[str, Any]) -> dict[str, Any]:
    """Vereinheitlicht and validate Projekt für die weitere Verarbeitung."""
    if not isinstance(project, dict):
        raise ValueError("Ungültiges Projektformat.")

    version = project.get("format_version")
    if version != PROJECT_FORMAT_VERSION:
        raise ValueError(
            f"Nicht unterstützte Projektversion: {version}. "
            f"Erwartet wird Version {PROJECT_FORMAT_VERSION}."
        )

    tables = project.get("tables")
    if not isinstance(tables, dict):
        raise ValueError("Die Projektdatei enthält keine gültigen Tabellendaten.")

    normalized_tables: dict[str, pd.DataFrame] = {}

    for key, columns in TABLE_SCHEMAS.items():
        raw_records = tables.get(key, [])
        if not isinstance(raw_records, list):
            raise ValueError(f"Die Tabelle '{key}' hat ein ungültiges Format.")

        dataframe = pd.DataFrame(raw_records)
        if dataframe.empty:
            dataframe = pd.DataFrame(columns=columns)
        else:
            optional = set(OPTIONAL_COLUMNS_WITH_DEFAULTS.get(key, {}))
            required = set(columns) - optional
            missing_required = required.difference(dataframe.columns)
            if missing_required:
                missing = ", ".join(sorted(missing_required))
                raise ValueError(f"In '{key}' fehlen Spalten: {missing}.")

            for column, default in OPTIONAL_COLUMNS_WITH_DEFAULTS.get(key, {}).items():
                if column not in dataframe.columns:
                    dataframe[column] = default

            dataframe = dataframe[columns].copy()

        normalized_tables[key] = _normalize_dataframe(key, dataframe)

    _normalize_availability_probabilities(normalized_tables)
    _normalize_technical_probabilities(normalized_tables)
    _normalize_model_sequences(normalized_tables)
    _validate_references(normalized_tables)
    _validate_business_rules(normalized_tables)

    return {
        "format_version": PROJECT_FORMAT_VERSION,
        "business_name": str(project.get("business_name", "") or "").strip(),
        "tables": normalized_tables,
    }

def safe_project_filename(business_name: str, extension: str) -> str:
    """Bereitet Projekt filename für eine sichere Verwendung vor."""
    raw_name = business_name.strip() or "rbd_projekt"
    safe_name = re.sub(r"[^A-Za-z0-9ÄÖÜäöüß_-]+", "_", raw_name).strip("_")
    safe_name = safe_name[:80] or "rbd_projekt"
    return f"{safe_name}.{extension.lstrip('.')}"

def _ensure_optional_columns(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Stellt sicher, dass optionale Tabellenspalten vollständig vorhanden ist."""
    result: dict[str, pd.DataFrame] = {}
    for key, columns in TABLE_SCHEMAS.items():
        dataframe = tables[key].copy()
        for column, default in OPTIONAL_COLUMNS_WITH_DEFAULTS.get(key, {}).items():
            if column not in dataframe.columns:
                dataframe[column] = default
        result[key] = dataframe[columns].copy()
    return result

def _normalize_dataframe(key: str, dataframe: pd.DataFrame) -> pd.DataFrame:
    """Vereinheitlicht das DataFrame für die weitere Verarbeitung."""
    df = dataframe.copy()

    for column in STRING_COLUMNS[key]:
        if column in df.columns:
            df[column] = df[column].fillna("").astype(str).str.strip()

    for column in NUMERIC_COLUMNS[key]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    if key == "processes" and not df.empty:
        if df["sort_order"].isna().any():
            raise ValueError("Mindestens ein Prozess besitzt keine gültige Reihenfolge.")
        df["sort_order"] = df["sort_order"].astype(int)
        df = df.sort_values("sort_order").reset_index(drop=True)

    return df.reset_index(drop=True)

def _normalize_availability_probabilities(
    tables: dict[str, pd.DataFrame],
) -> None:
    """Gleicht den gespeicherten A-Wert mit λ / (λ + μ) ab."""
    components = tables["components"]
    if components.empty:
        return
    failure = pd.to_numeric(components["failure_rate"], errors="coerce")
    repair = pd.to_numeric(components["repair_rate"], errors="coerce")
    mode = components.get("probability_mode", pd.Series("direct", index=components.index)).fillna("direct").astype(str)
    valid = failure.notna() & repair.notna() & (failure >= 0) & (repair > 0) & (mode != "derived")
    components.loc[valid, "probability_a"] = (
        failure.loc[valid] / (failure.loc[valid] + repair.loc[valid])
    )


def _normalize_technical_probabilities(tables: dict[str, pd.DataFrame]) -> None:
    """Berechnet aus technischen Zerlegungen abgeleitete Probabilities neu."""
    from core.technical import recalculate_component_probabilities

    tables["components"] = recalculate_component_probabilities(
        tables["components"],
        tables["technical_decompositions"],
        tables["technical_members"],
    )[COMPONENT_COLUMNS]


def _normalize_model_sequences(tables: dict[str, pd.DataFrame]) -> None:
    """Vereinheitlicht die Reihenfolge der Modellierung für die weitere Verarbeitung."""
    direct = tables["direct_usages"]
    blocks = tables["blocks"]

    process_ids = set(direct["process_id"].dropna().astype(str))
    process_ids.update(blocks["process_id"].dropna().astype(str))

    for process_id in process_ids:
        entries: list[tuple[str, str, float | None]] = []

        for _, row in direct.loc[direct["process_id"].astype(str) == process_id].iterrows():
            entries.append(("direct", str(row["usage_id"]), _to_optional_float(row["sequence_order"])))
        for _, row in blocks.loc[blocks["process_id"].astype(str) == process_id].iterrows():
            entries.append(("block", str(row["block_id"]), _to_optional_float(row["sequence_order"])))

        type_order = {"direct": 0, "block": 1}
        entries.sort(
            key=lambda item: (
                item[2] is None,
                item[2] if item[2] is not None else float("inf"),
                type_order.get(item[0], 9),
                item[1],
            )
        )

        for order, (element_type, element_id, _) in enumerate(entries, start=1):
            if element_type == "direct":
                mask = direct["usage_id"].astype(str) == element_id
                direct.loc[mask, "sequence_order"] = order
            else:
                mask = blocks["block_id"].astype(str) == element_id
                blocks.loc[mask, "sequence_order"] = order

    if not direct.empty:
        direct["sequence_order"] = pd.to_numeric(direct["sequence_order"], errors="coerce").astype("Int64")
    if not blocks.empty:
        blocks["sequence_order"] = pd.to_numeric(blocks["sequence_order"], errors="coerce").astype("Int64")

def _to_optional_float(value: Any) -> float | None:
    """Wandelt einen optionalen Eingabewert in eine Fließkommazahl um."""
    if pd.isna(value):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def _validate_references(tables: dict[str, pd.DataFrame]) -> None:
    """Prüft die Referenzen zwischen den Modelldaten auf gültige und konsistente Werte."""
    components = tables["components"]
    processes = tables["processes"]
    direct_usages = tables["direct_usages"]
    blocks = tables["blocks"]
    block_members = tables["block_members"]
    technical_decompositions = tables["technical_decompositions"]
    technical_members = tables["technical_members"]

    _require_unique_nonempty(components, "component_id", "Komponenten-ID")
    _require_unique_nonempty(processes, "process_id", "Prozess-ID")
    _require_unique_nonempty(direct_usages, "usage_id", "Nutzungs-ID")
    _require_unique_nonempty(blocks, "block_id", "Block-ID")
    _require_unique_nonempty(technical_decompositions, "parent_component_id", "Übergeordnete Komponenten-ID der technischen Zerlegung")

    component_ids = set(components["component_id"])
    process_ids = set(processes["process_id"])
    block_ids = set(blocks["block_id"])

    for _, row in direct_usages.iterrows():
        if row["component_id"] not in component_ids:
            raise ValueError(f"Unbekannte Komponente in direkter Nutzung: {row['component_id']}.")
        if row["process_id"] not in process_ids:
            raise ValueError(f"Unbekannter Prozess in direkter Nutzung: {row['process_id']}.")

    for _, row in blocks.iterrows():
        if row["process_id"] not in process_ids:
            raise ValueError(f"Unbekannter Prozess im Block {row['block_id']}.")

    for _, row in block_members.iterrows():
        if row["block_id"] not in block_ids:
            raise ValueError(f"Unbekannter Z-Block in Blockmitgliedern: {row['block_id']}.")
        if row["component_id"] not in component_ids:
            raise ValueError(f"Unbekannte Komponente im Block {row['block_id']}.")
        if row["process_id"] not in process_ids:
            raise ValueError(f"Unbekannter Prozess im Block {row['block_id']}.")

        block_process = blocks.loc[
            blocks["block_id"] == row["block_id"],
            "process_id",
        ].iloc[0]
        if row["process_id"] != block_process:
            raise ValueError(
                f"Block {row['block_id']} und Blockmitglied besitzen unterschiedliche Prozesse."
            )

    decomposition_parents = set(technical_decompositions["parent_component_id"].astype(str))
    for _, row in technical_decompositions.iterrows():
        if str(row["parent_component_id"]) not in component_ids:
            raise ValueError(f"Unbekannte übergeordnete Komponente in technischer Zerlegung: {row['parent_component_id']}.")

    for _, row in technical_members.iterrows():
        parent_id = str(row["parent_component_id"])
        child_id = str(row["child_component_id"])
        if parent_id not in decomposition_parents:
            raise ValueError(f"Technisches Unterelement verweist auf keine Zerlegung: {parent_id}.")
        if child_id not in component_ids:
            raise ValueError(f"Unbekannte Unterkomponente in technischer Zerlegung: {child_id}.")
        if parent_id == child_id:
            raise ValueError(f"Komponente {parent_id} kann nicht sich selbst untergeordnet werden.")

    from core.technical import validate_no_cycles
    validate_no_cycles(technical_members)

def _validate_business_rules(tables: dict[str, pd.DataFrame]) -> None:
    """Prüft die fachlichen Modellregeln auf gültige und konsistente Werte."""
    components = tables["components"]
    direct_usages = tables["direct_usages"]
    blocks = tables["blocks"]
    block_members = tables["block_members"]
    technical_decompositions = tables["technical_decompositions"]
    technical_members = tables["technical_members"]

    for column in [
        "probability_a", "probability_c", "probability_i", "probability_au",
        "direct_probability_c", "direct_probability_i", "direct_probability_au",
    ]:
        values = components[column]
        if values.isna().any() or ((values < 0) | (values > 1)).any():
            raise ValueError(f"Ungültige Probability-Werte in '{column}'.")

    if not components.empty:
        if components["failure_rate"].isna().any() or (components["failure_rate"] < 0).any():
            raise ValueError("Ungültige Ausfallrate λ in der Komponentenliste.")
        if components["repair_rate"].isna().any() or (components["repair_rate"] <= 0).any():
            raise ValueError("Ungültige Wiederherstellungsrate μ in der Komponentenliste.")

    for key, dataframe in [("direct_usages", direct_usages), ("block_members", block_members)]:
        for column in ["impact_a", "impact_c", "impact_i", "impact_au"]:
            if dataframe[column].isna().any() or (dataframe[column] < 0).any():
                raise ValueError(f"Ungültige Impact-Werte in '{key}.{column}'.")

    _validate_unique_component_usage_per_process(direct_usages, block_members)

    valid_block_types = {"weighted", "redundancy"}
    invalid_types = set(blocks["block_type"]).difference(valid_block_types)
    if invalid_types:
        raise ValueError(f"Unbekannte Blocktypen: {', '.join(sorted(invalid_types))}.")

    for _, block in blocks.iterrows():
        block_id = block["block_id"]
        members = block_members.loc[block_members["block_id"] == block_id]

        if block["block_type"] == "weighted":
            if len(members) < 2:
                raise ValueError(f"Gewichteter Block {block_id} benötigt mindestens zwei Komponenten.")
            weights = pd.to_numeric(members["weight"], errors="coerce")
            if weights.isna().any() or (weights < 0).any():
                raise ValueError(f"Ungültige Gewichte im Block {block_id}.")
            if abs(float(weights.sum()) - 1.0) > 1e-6:
                raise ValueError(f"Die Gewichte im Block {block_id} müssen zusammen 100 % ergeben.")

        if block["block_type"] == "redundancy" and len(members) != 2:
            raise ValueError(
                f"Redundanzblock {block_id} benötigt in der aktuellen Version genau zwei Komponenten."
            )

    valid_relations = {"direct", "redundancy", "weighted"}
    invalid_relations = set(technical_decompositions["relation_type"]).difference(valid_relations)
    if invalid_relations:
        raise ValueError(
            "Unbekannte technische Verknüpfungsformen: " + ", ".join(sorted(invalid_relations)) + "."
        )

    process_used_components = set(direct_usages["component_id"].astype(str))
    process_used_components.update(block_members["component_id"].astype(str))
    technical_child_ids = set(technical_members["child_component_id"].astype(str))
    overlap = process_used_components.intersection(technical_child_ids)
    if overlap:
        component_id = sorted(overlap)[0]
        raise ValueError(
            f"Technische Unterkomponente {component_id} wird gleichzeitig auf Prozessebene verwendet."
        )

    if technical_members["child_component_id"].astype(str).duplicated().any():
        duplicate_child = technical_members.loc[
            technical_members["child_component_id"].astype(str).duplicated(keep=False),
            "child_component_id",
        ].astype(str).iloc[0]
        raise ValueError(
            f"Unterkomponente {duplicate_child} ist mehreren technischen Komponenten untergeordnet."
        )

    for _, decomposition in technical_decompositions.iterrows():
        parent_id = str(decomposition["parent_component_id"])
        members = technical_members.loc[
            technical_members["parent_component_id"].astype(str) == parent_id
        ]
        if len(members) < 2:
            raise ValueError(f"Technische Zerlegung {parent_id} benötigt mindestens zwei Unterkomponenten.")
        if members["child_component_id"].astype(str).duplicated().any():
            raise ValueError(f"Technische Zerlegung {parent_id} enthält eine Unterkomponente mehrfach.")
        if str(decomposition["relation_type"]) == "weighted":
            weights = pd.to_numeric(members["weight"], errors="coerce")
            if weights.isna().any() or (weights < 0).any():
                raise ValueError(f"Ungültige Gewichte in der technischen Zerlegung {parent_id}.")
            if abs(float(weights.sum()) - 1.0) > 1e-6:
                raise ValueError(
                    f"Die Gewichte der technischen Zerlegung {parent_id} müssen zusammen 100 % ergeben."
                )

    _validate_sequence_orders(direct_usages, blocks)

def _validate_unique_component_usage_per_process(
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Prüft, dass eine Komponente innerhalb eines Prozessschritts nur einmal verwendet wird."""
    frames: list[pd.DataFrame] = []
    if not direct_usages.empty:
        frames.append(direct_usages[["process_id", "component_id"]].copy())
    if not block_members.empty:
        frames.append(block_members[["process_id", "component_id"]].copy())
    if not frames:
        return

    combined = pd.concat(frames, ignore_index=True).astype(str)
    duplicates = combined.loc[
        combined.duplicated(["process_id", "component_id"], keep=False)
    ]
    if duplicates.empty:
        return
    row = duplicates.iloc[0]
    raise ValueError(
        f"Komponente {row['component_id']} wird im Prozess "
        f"{row['process_id']} mehrfach verwendet. Eine Komponente darf je "
        "Prozess nur einmal direkt oder innerhalb eines Z-Blocks vorkommen."
    )


def _validate_sequence_orders(direct_usages: pd.DataFrame, blocks: pd.DataFrame) -> None:
    """Prüft die Reihenfolgen der Modellierung auf gültige und konsistente Werte."""
    process_ids = set(direct_usages["process_id"].astype(str))
    process_ids.update(blocks["process_id"].astype(str))

    for process_id in process_ids:
        values = [
            *pd.to_numeric(
                direct_usages.loc[
                    direct_usages["process_id"].astype(str) == process_id,
                    "sequence_order",
                ],
                errors="coerce",
            ).dropna().astype(int).tolist(),
            *pd.to_numeric(
                blocks.loc[
                    blocks["process_id"].astype(str) == process_id,
                    "sequence_order",
                ],
                errors="coerce",
            ).dropna().astype(int).tolist(),
        ]

        if sorted(values) != list(range(1, len(values) + 1)):
            raise ValueError(f"Ungültige RBD-Reihenfolge im Prozess {process_id}.")

def _require_unique_nonempty(dataframe: pd.DataFrame, column: str, label: str) -> None:
    """Prüft eindeutig nonempty und meldet ungültige Eingaben."""
    if dataframe.empty:
        return
    if (dataframe[column].astype(str).str.strip() == "").any():
        raise ValueError(f"{label} darf nicht leer sein.")
    if dataframe[column].duplicated().any():
        raise ValueError(f"{label} muss eindeutig sein.")

def _records_without_nan(dataframe: pd.DataFrame) -> list[dict[str, Any]]:
    """Wandelt Tabellenzeilen in Datensätze um und entfernt leere NaN-Werte."""
    clean = dataframe.copy().astype(object).where(pd.notna(dataframe), None)
    return clean.to_dict(orient="records")
