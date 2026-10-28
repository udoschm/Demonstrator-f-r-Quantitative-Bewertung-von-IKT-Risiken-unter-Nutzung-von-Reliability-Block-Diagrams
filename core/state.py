"""Definiert die Tabellenstrukturen im Session State und enthält die Funktionen zum Anlegen, Ändern und Löschen von Modelldaten.

Autor: Udo Schmidt
"""

from __future__ import annotations

import re

import pandas as pd
import streamlit as st


# Einheitliche Tabellenschemata für die im Session State gespeicherten Modelldaten.
COMPONENT_COLUMNS = [
    "component_id",
    "name",
    "failure_rate",
    "repair_rate",
    "probability_a",
    "probability_c",
    "probability_i",
    "probability_au",
    "direct_probability_c",
    "direct_probability_i",
    "direct_probability_au",
    "probability_mode",
]

PROCESS_COLUMNS = [
    "process_id",
    "name",
    "description",
    "sort_order",
]

DIRECT_USAGE_COLUMNS = [
    "usage_id",
    "process_id",
    "component_id",
    "sequence_order",
    "impact_a",
    "impact_c",
    "impact_i",
    "impact_au",
]

BLOCK_COLUMNS = [
    "block_id",
    "process_id",
    "name",
    "block_type",
    "sequence_order",
]

BLOCK_MEMBER_COLUMNS = [
    "block_id",
    "process_id",
    "component_id",
    "weight",
    "impact_a",
    "impact_c",
    "impact_i",
    "impact_au",
]

TECHNICAL_DECOMPOSITION_COLUMNS = [
    "parent_component_id",
    "relation_type",
]

TECHNICAL_MEMBER_COLUMNS = [
    "parent_component_id",
    "child_component_id",
    "weight",
    "sort_order",
]


def _empty_dataframe(columns: list[str]) -> pd.DataFrame:
    """Erzeugt ein leeres DataFrame mit der vorgegebenen Tabellenstruktur."""
    return pd.DataFrame(columns=columns)


def initialize_session_state() -> None:
    """Initialisiert und migriert die zentrale Datenhaltung der Streamlit-Session."""
    st.session_state.setdefault("business_name", "")
    st.session_state.setdefault("components", _empty_dataframe(COMPONENT_COLUMNS))
    st.session_state.setdefault("processes", _empty_dataframe(PROCESS_COLUMNS))
    st.session_state.setdefault("direct_usages", _empty_dataframe(DIRECT_USAGE_COLUMNS))
    st.session_state.setdefault("blocks", _empty_dataframe(BLOCK_COLUMNS))
    st.session_state.setdefault("block_members", _empty_dataframe(BLOCK_MEMBER_COLUMNS))
    st.session_state.setdefault("technical_decompositions", _empty_dataframe(TECHNICAL_DECOMPOSITION_COLUMNS))
    st.session_state.setdefault("technical_members", _empty_dataframe(TECHNICAL_MEMBER_COLUMNS))

    _ensure_dataframe_schema("components", COMPONENT_COLUMNS)
    _ensure_dataframe_schema("processes", PROCESS_COLUMNS)
    _ensure_dataframe_schema("direct_usages", DIRECT_USAGE_COLUMNS)
    _ensure_dataframe_schema("blocks", BLOCK_COLUMNS)
    _ensure_dataframe_schema("block_members", BLOCK_MEMBER_COLUMNS)
    _ensure_dataframe_schema("technical_decompositions", TECHNICAL_DECOMPOSITION_COLUMNS)
    _ensure_dataframe_schema("technical_members", TECHNICAL_MEMBER_COLUMNS)
    _sync_technical_probability_modes()
    _recalculate_technical_probabilities()
    _migrate_model_sequences()


def _ensure_dataframe_schema(state_key: str, columns: list[str]) -> None:
    """Stellt sicher, dass dataframe schema vollständig vorhanden ist."""
    dataframe = st.session_state[state_key].copy()
    for column in columns:
        if column not in dataframe.columns:
            dataframe[column] = pd.NA
    st.session_state[state_key] = dataframe[columns].copy()


def next_id(dataframe: pd.DataFrame, column: str, prefix: str) -> str:
    """Erzeugt die nächste numerische ID, z. B. K1, K2 oder Z1."""
    if dataframe.empty:
        return f"{prefix}1"

    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    numbers: list[int] = []

    for raw_value in dataframe[column].dropna().astype(str):
        match = pattern.match(raw_value)
        if match:
            numbers.append(int(match.group(1)))

    return f"{prefix}{max(numbers, default=0) + 1}"


def next_sequence_order(process_id: str) -> int:
    """Ermittelt den nächsten Wert für Reihenfolge Reihenfolge."""
    entries = _model_sequence_entries(process_id)
    if entries.empty:
        return 1
    return int(entries["sequence_order"].max()) + 1


# CRUD-Funktionen für technische Komponenten.
def add_component(component: dict) -> None:
    """Fügt Komponente hinzu."""
    record = dict(component)
    record.setdefault("probability_mode", "direct")
    st.session_state.components = pd.concat(
        [st.session_state.components, pd.DataFrame([record])],
        ignore_index=True,
    )[COMPONENT_COLUMNS]
    _recalculate_technical_probabilities()


def update_component(component_id: str, values: dict) -> None:
    """Aktualisiert Komponente."""
    mask = st.session_state.components["component_id"].astype(str) == str(component_id)
    if not mask.any():
        raise ValueError(f"Komponente {component_id} wurde nicht gefunden.")

    allowed_columns = set(COMPONENT_COLUMNS) - {"component_id"}
    for key, value in values.items():
        if key in allowed_columns:
            st.session_state.components.loc[mask, key] = value
            if key in {"probability_c", "probability_i", "probability_au"}:
                raw_key = f"direct_{key}"
                if raw_key in COMPONENT_COLUMNS:
                    st.session_state.components.loc[mask, raw_key] = value
    _recalculate_technical_probabilities()


def delete_component(component_id: str) -> None:
    """Entfernt eine Komponente, sofern sie nicht als Unterkomponente gebunden ist."""
    component_id = str(component_id)
    parent_ids = list(dict.fromkeys(
        st.session_state.technical_members.loc[
            st.session_state.technical_members["child_component_id"].astype(str) == component_id,
            "parent_component_id",
        ].astype(str)
    ))
    if parent_ids:
        labels: list[str] = []
        for parent_id in parent_ids:
            parent_rows = st.session_state.components.loc[
                st.session_state.components["component_id"].astype(str) == parent_id
            ]
            if parent_rows.empty:
                labels.append(parent_id)
            else:
                labels.append(f"{parent_id} · {parent_rows.iloc[0]['name']}")
        raise ValueError(
            f"{component_id} wird als Unterkomponente von {', '.join(labels)} verwendet. "
            "Entferne die Komponente zuerst aus der technischen Zerlegung."
        )

    st.session_state.technical_decompositions = st.session_state.technical_decompositions.loc[
        st.session_state.technical_decompositions["parent_component_id"].astype(str) != component_id
    ].reset_index(drop=True)
    st.session_state.technical_members = st.session_state.technical_members.loc[
        st.session_state.technical_members["parent_component_id"].astype(str) != component_id
    ].reset_index(drop=True)

    affected_processes = set(
        st.session_state.direct_usages.loc[
            st.session_state.direct_usages["component_id"].astype(str) == str(component_id),
            "process_id",
        ].astype(str)
    )
    affected_processes.update(
        st.session_state.block_members.loc[
            st.session_state.block_members["component_id"].astype(str) == str(component_id),
            "process_id",
        ].astype(str)
    )

    st.session_state.components = st.session_state.components.loc[
        st.session_state.components["component_id"].astype(str) != str(component_id)
    ].reset_index(drop=True)

    st.session_state.direct_usages = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["component_id"].astype(str) != str(component_id)
    ].reset_index(drop=True)

    affected_blocks = set(
        st.session_state.block_members.loc[
            st.session_state.block_members["component_id"].astype(str) == str(component_id),
            "block_id",
        ].astype(str)
    )

    st.session_state.block_members = st.session_state.block_members.loc[
        st.session_state.block_members["component_id"].astype(str) != str(component_id)
    ].reset_index(drop=True)

    for block_id in affected_blocks:
        remaining = st.session_state.block_members.loc[
            st.session_state.block_members["block_id"].astype(str) == block_id
        ]
        block_rows = st.session_state.blocks.loc[
            st.session_state.blocks["block_id"].astype(str) == block_id
        ]
        if block_rows.empty:
            continue

        block_type = str(block_rows.iloc[0]["block_type"])
        if len(remaining) < 2 or (block_type == "redundancy" and len(remaining) != 2):
            delete_block(block_id)

    for process_id in affected_processes:
        normalize_model_sequence(process_id)
    _sync_technical_probability_modes()
    _recalculate_technical_probabilities()


def set_technical_decomposition(
    parent_component_id: str,
    relation_type: str,
    child_component_ids: list[str],
    weights: dict[str, float] | None = None,
) -> None:
    """Legt die technische Zerlegung einer Komponente an oder ersetzt sie."""
    from core.technical import VALID_RELATION_TYPES, would_create_cycle

    parent_component_id = str(parent_component_id)
    child_ids = [str(value) for value in child_component_ids]
    if relation_type not in VALID_RELATION_TYPES:
        raise ValueError("Unbekannte technische Verknüpfungsform.")
    if len(child_ids) < 2:
        raise ValueError("Eine technische Zerlegung benötigt mindestens zwei Unterkomponenten.")
    if len(set(child_ids)) != len(child_ids):
        raise ValueError("Eine Unterkomponente darf innerhalb derselben Zerlegung nur einmal vorkommen.")

    component_ids = set(st.session_state.components["component_id"].astype(str))
    if parent_component_id not in component_ids:
        raise ValueError(f"Komponente {parent_component_id} wurde nicht gefunden.")
    missing = [value for value in child_ids if value not in component_ids]
    if missing:
        raise ValueError(f"Unbekannte Unterkomponente: {missing[0]}.")

    process_used = set(st.session_state.direct_usages["component_id"].astype(str))
    process_used.update(st.session_state.block_members["component_id"].astype(str))
    invalid_children = [value for value in child_ids if value in process_used]
    if invalid_children:
        raise ValueError(
            f"{invalid_children[0]} wird bereits auf Prozessebene verwendet und kann deshalb nicht gleichzeitig "
            "als technische Unterkomponente geführt werden."
        )

    remaining_members = st.session_state.technical_members.loc[
        st.session_state.technical_members["parent_component_id"].astype(str) != parent_component_id
    ].copy()
    assigned_elsewhere = set(remaining_members["child_component_id"].astype(str))
    duplicate_parenting = [child_id for child_id in child_ids if child_id in assigned_elsewhere]
    if duplicate_parenting:
        raise ValueError(
            f"{duplicate_parenting[0]} ist bereits einer anderen technischen Komponente untergeordnet. "
            "Unterkomponenten werden im Grundmodell nur einmal in der technischen Hierarchie geführt."
        )
    for child_id in child_ids:
        if would_create_cycle(parent_component_id, child_id, remaining_members):
            raise ValueError(
                f"{child_id} kann nicht unter {parent_component_id} eingeordnet werden, da dadurch ein Zyklus entstehen würde."
            )

    weights = weights or {}
    if relation_type == "weighted":
        numeric_weights = [float(weights.get(child_id, 0.0)) for child_id in child_ids]
        if any(value < 0 for value in numeric_weights):
            raise ValueError("Gewichte dürfen nicht negativ sein.")
        if abs(sum(numeric_weights) - 1.0) > 1e-6:
            raise ValueError("Die Gewichte der technischen Zerlegung müssen zusammen 100 % ergeben.")

    st.session_state.technical_decompositions = st.session_state.technical_decompositions.loc[
        st.session_state.technical_decompositions["parent_component_id"].astype(str) != parent_component_id
    ].reset_index(drop=True)
    st.session_state.technical_members = remaining_members.reset_index(drop=True)

    st.session_state.technical_decompositions = pd.concat(
        [
            st.session_state.technical_decompositions,
            pd.DataFrame([{"parent_component_id": parent_component_id, "relation_type": relation_type}]),
        ],
        ignore_index=True,
    )[TECHNICAL_DECOMPOSITION_COLUMNS]

    member_rows = []
    for order, child_id in enumerate(child_ids, start=1):
        member_rows.append(
            {
                "parent_component_id": parent_component_id,
                "child_component_id": child_id,
                "weight": float(weights.get(child_id, 0.0)) if relation_type == "weighted" else pd.NA,
                "sort_order": order,
            }
        )
    st.session_state.technical_members = pd.concat(
        [st.session_state.technical_members, pd.DataFrame(member_rows)],
        ignore_index=True,
    )[TECHNICAL_MEMBER_COLUMNS]
    _sync_technical_probability_modes()
    _recalculate_technical_probabilities()


def clear_technical_decomposition(parent_component_id: str) -> None:
    """Entfernt eine technische Zerlegung; direkte Eingabewerte werden wieder wirksam."""
    parent_component_id = str(parent_component_id)
    st.session_state.technical_decompositions = st.session_state.technical_decompositions.loc[
        st.session_state.technical_decompositions["parent_component_id"].astype(str) != parent_component_id
    ].reset_index(drop=True)
    st.session_state.technical_members = st.session_state.technical_members.loc[
        st.session_state.technical_members["parent_component_id"].astype(str) != parent_component_id
    ].reset_index(drop=True)
    _sync_technical_probability_modes()
    _recalculate_technical_probabilities()


def _sync_technical_probability_modes() -> None:
    """Gleicht den Probability-Modus der Komponenten mit vorhandenen Zerlegungen ab."""
    if st.session_state.components.empty:
        return
    parent_ids = set(
        st.session_state.technical_decompositions["parent_component_id"].dropna().astype(str)
    )
    st.session_state.components["probability_mode"] = st.session_state.components["component_id"].astype(str).map(
        lambda value: "derived" if value in parent_ids else "direct"
    )


def _recalculate_technical_probabilities() -> None:
    """Berechnet alle aus technischen Zerlegungen abgeleiteten Probabilities neu."""
    if st.session_state.components.empty:
        return
    from core.technical import recalculate_component_probabilities

    st.session_state.components = recalculate_component_probabilities(
        st.session_state.components,
        st.session_state.technical_decompositions,
        st.session_state.technical_members,
    )[COMPONENT_COLUMNS]


# CRUD-Funktionen für fachliche Prozessschritte.
def add_process(process: dict) -> None:
    """Fügt die Prozesswerte hinzu."""
    st.session_state.processes = pd.concat(
        [st.session_state.processes, pd.DataFrame([process])],
        ignore_index=True,
    )[PROCESS_COLUMNS]
    _normalize_process_order()


def update_process(
    process_id: str,
    *,
    name: str,
    description: str,
    target_position: int | None = None,
) -> None:
    """Aktualisiert die Prozesswerte."""
    processes = st.session_state.processes.copy()
    mask = processes["process_id"].astype(str) == str(process_id)
    if not mask.any():
        raise ValueError(f"Prozess {process_id} wurde nicht gefunden.")

    processes.loc[mask, "name"] = name
    processes.loc[mask, "description"] = description
    st.session_state.processes = processes

    if target_position is not None:
        _set_process_position(process_id, target_position)
    else:
        _normalize_process_order()


def move_process(process_id: str, direction: int) -> None:
    """Verschiebt einen Prozessschritt an eine neue Position im Ablauf."""
    if direction not in {-1, 1}:
        raise ValueError("Die Verschieberichtung muss -1 oder +1 sein.")

    ordered = st.session_state.processes.sort_values("sort_order").reset_index(drop=True)
    indices = ordered.index[ordered["process_id"].astype(str) == str(process_id)].tolist()
    if not indices:
        raise ValueError(f"Prozess {process_id} wurde nicht gefunden.")

    current_index = indices[0]
    target_index = current_index + direction
    if target_index < 0 or target_index >= len(ordered):
        return

    ordered.iloc[[current_index, target_index]] = ordered.iloc[[target_index, current_index]].to_numpy()
    ordered["sort_order"] = range(1, len(ordered) + 1)
    st.session_state.processes = ordered


def delete_process(process_id: str) -> None:
    """Entfernt die Prozesswerte nach der vorgesehenen Bestätigung."""
    block_ids = st.session_state.blocks.loc[
        st.session_state.blocks["process_id"].astype(str) == str(process_id),
        "block_id",
    ].astype(str).tolist()

    st.session_state.processes = st.session_state.processes.loc[
        st.session_state.processes["process_id"].astype(str) != str(process_id)
    ].reset_index(drop=True)

    st.session_state.direct_usages = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["process_id"].astype(str) != str(process_id)
    ].reset_index(drop=True)

    st.session_state.blocks = st.session_state.blocks.loc[
        st.session_state.blocks["process_id"].astype(str) != str(process_id)
    ].reset_index(drop=True)

    if block_ids:
        st.session_state.block_members = st.session_state.block_members.loc[
            ~st.session_state.block_members["block_id"].astype(str).isin(block_ids)
        ].reset_index(drop=True)

    _normalize_process_order()


def _set_process_position(process_id: str, target_position: int) -> None:
    """Setzt Prozess position im aktuellen Zustand."""
    ordered = st.session_state.processes.sort_values("sort_order").reset_index(drop=True)
    if ordered.empty:
        return

    target_position = max(1, min(int(target_position), len(ordered)))
    selected = ordered.loc[ordered["process_id"].astype(str) == str(process_id)]
    if selected.empty:
        raise ValueError(f"Prozess {process_id} wurde nicht gefunden.")

    remaining = ordered.loc[ordered["process_id"].astype(str) != str(process_id)].copy()
    selected_row = selected.iloc[[0]].copy()

    insert_at = target_position - 1
    reordered = pd.concat(
        [remaining.iloc[:insert_at], selected_row, remaining.iloc[insert_at:]],
        ignore_index=True,
    )
    reordered["sort_order"] = range(1, len(reordered) + 1)
    st.session_state.processes = reordered


def _normalize_process_order() -> None:
    """Vereinheitlicht Prozess Reihenfolge für die weitere Verarbeitung."""
    if st.session_state.processes.empty:
        return

    ordered = st.session_state.processes.sort_values("sort_order").reset_index(drop=True)
    ordered["sort_order"] = range(1, len(ordered) + 1)
    st.session_state.processes = ordered


# Funktionen für direkte Zuordnungen zwischen Prozessen und Komponenten.
def add_direct_usage(usage: dict) -> None:
    """Fügt eine direkte Komponentennutzung zur Modellierung hinzu."""
    record = dict(usage)
    record.setdefault("sequence_order", next_sequence_order(str(record["process_id"])))
    st.session_state.direct_usages = pd.concat(
        [st.session_state.direct_usages, pd.DataFrame([record])],
        ignore_index=True,
    )[DIRECT_USAGE_COLUMNS]
    normalize_model_sequence(str(record["process_id"]))


def update_direct_usage(usage_id: str, values: dict) -> None:
    """Aktualisiert eine bestehende direkte Komponentennutzung."""
    mask = st.session_state.direct_usages["usage_id"].astype(str) == str(usage_id)
    if not mask.any():
        raise ValueError(f"Direkte Nutzung {usage_id} wurde nicht gefunden.")

    allowed_columns = set(DIRECT_USAGE_COLUMNS) - {"usage_id", "process_id", "sequence_order"}
    for key, value in values.items():
        if key in allowed_columns:
            st.session_state.direct_usages.loc[mask, key] = value


def delete_direct_usage(usage_id: str) -> None:
    """Entfernt eine direkte Komponentennutzung aus der Modellierung."""
    rows = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["usage_id"].astype(str) == str(usage_id)
    ]
    process_id = str(rows.iloc[0]["process_id"]) if not rows.empty else None

    st.session_state.direct_usages = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["usage_id"].astype(str) != str(usage_id)
    ].reset_index(drop=True)

    if process_id:
        normalize_model_sequence(process_id)


# Funktionen für gewichtete und redundante Z-Blöcke.
def add_block(block: dict, members: list[dict]) -> None:
    """Fügt einen neuen Zwischenblock zur Modellierung hinzu."""
    record = dict(block)
    record.setdefault("sequence_order", next_sequence_order(str(record["process_id"])))
    st.session_state.blocks = pd.concat(
        [st.session_state.blocks, pd.DataFrame([record])],
        ignore_index=True,
    )[BLOCK_COLUMNS]
    st.session_state.block_members = pd.concat(
        [st.session_state.block_members, pd.DataFrame(members)],
        ignore_index=True,
    )[BLOCK_MEMBER_COLUMNS]
    normalize_model_sequence(str(record["process_id"]))


def update_block(block_id: str, *, name: str, members: list[dict]) -> None:
    """Aktualisiert die Daten eines bestehenden Zwischenblocks."""
    block_mask = st.session_state.blocks["block_id"].astype(str) == str(block_id)
    if not block_mask.any():
        raise ValueError(f"Z-Block {block_id} wurde nicht gefunden.")

    st.session_state.blocks.loc[block_mask, "name"] = name

    remaining_members = st.session_state.block_members.loc[
        st.session_state.block_members["block_id"].astype(str) != str(block_id)
    ].copy()
    replacement = pd.DataFrame(members, columns=BLOCK_MEMBER_COLUMNS)
    st.session_state.block_members = pd.concat(
        [remaining_members, replacement],
        ignore_index=True,
    )[BLOCK_MEMBER_COLUMNS]


def delete_block(block_id: str) -> None:
    """Entfernt einen Zwischenblock und die zugehörigen Mitglieder aus der Modellierung."""
    rows = st.session_state.blocks.loc[
        st.session_state.blocks["block_id"].astype(str) == str(block_id)
    ]
    process_id = str(rows.iloc[0]["process_id"]) if not rows.empty else None

    st.session_state.blocks = st.session_state.blocks.loc[
        st.session_state.blocks["block_id"].astype(str) != str(block_id)
    ].reset_index(drop=True)
    st.session_state.block_members = st.session_state.block_members.loc[
        st.session_state.block_members["block_id"].astype(str) != str(block_id)
    ].reset_index(drop=True)

    if process_id:
        normalize_model_sequence(process_id)


def move_model_element(process_id: str, element_type: str, element_id: str, direction: int) -> None:
    """Verschiebt eine direkte Nutzung oder einen Z-Block innerhalb eines Prozess-RBDs."""
    if direction not in {-1, 1}:
        raise ValueError("Die Verschieberichtung muss -1 oder +1 sein.")

    entries = _model_sequence_entries(process_id)
    if entries.empty:
        return

    matches = entries.index[
        (entries["element_type"] == element_type)
        & (entries["element_id"].astype(str) == str(element_id))
    ].tolist()
    if not matches:
        raise ValueError("Der Modellbaustein wurde nicht gefunden.")

    current_index = matches[0]
    target_index = current_index + direction
    if target_index < 0 or target_index >= len(entries):
        return

    order = entries["sequence_order"].tolist()
    order[current_index], order[target_index] = order[target_index], order[current_index]
    entries["sequence_order"] = order

    for _, row in entries.iterrows():
        _set_model_element_sequence(
            str(row["element_type"]),
            str(row["element_id"]),
            int(row["sequence_order"]),
        )

    normalize_model_sequence(process_id)


def normalize_model_sequence(process_id: str) -> None:
    """Vereinheitlicht model Reihenfolge für die weitere Verarbeitung."""
    entries = _model_sequence_entries(process_id, normalize=False)
    if entries.empty:
        return

    entries["_type_order"] = entries["element_type"].map({"direct": 0, "block": 1}).fillna(9)
    entries = entries.sort_values(
        ["sequence_order", "_type_order", "element_id"],
        na_position="last",
    ).drop(columns=["_type_order"]).reset_index(drop=True)
    entries["sequence_order"] = range(1, len(entries) + 1)

    for _, row in entries.iterrows():
        _set_model_element_sequence(
            str(row["element_type"]),
            str(row["element_id"]),
            int(row["sequence_order"]),
        )


def get_model_sequence(process_id: str) -> pd.DataFrame:
    """Liefert die Modellierungselemente eines Prozesses in ihrer festgelegten Reihenfolge."""
    return _model_sequence_entries(process_id).copy()


def _model_sequence_entries(process_id: str, *, normalize: bool = True) -> pd.DataFrame:
    """Erstellt die sortierbaren Einträge für die Modellierungsreihenfolge."""
    direct = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["process_id"].astype(str) == str(process_id)
    ].copy()
    blocks = st.session_state.blocks.loc[
        st.session_state.blocks["process_id"].astype(str) == str(process_id)
    ].copy()

    rows: list[dict] = []
    for _, usage in direct.iterrows():
        rows.append(
            {
                "element_type": "direct",
                "element_id": str(usage["usage_id"]),
                "sequence_order": usage.get("sequence_order"),
            }
        )
    for _, block in blocks.iterrows():
        rows.append(
            {
                "element_type": "block",
                "element_id": str(block["block_id"]),
                "sequence_order": block.get("sequence_order"),
            }
        )

    result = pd.DataFrame(rows, columns=["element_type", "element_id", "sequence_order"])
    if result.empty:
        return result

    result["sequence_order"] = pd.to_numeric(result["sequence_order"], errors="coerce")
    if normalize and result["sequence_order"].isna().any():
        _assign_missing_sequence_orders(process_id, result)
        return _model_sequence_entries(process_id, normalize=False).sort_values("sequence_order").reset_index(drop=True)

    return result.sort_values("sequence_order", na_position="last").reset_index(drop=True)


def _assign_missing_sequence_orders(process_id: str, entries: pd.DataFrame) -> None:
    """Vergibt fehlende Reihenfolgen für bestehende Modellierungselemente."""
    valid = entries["sequence_order"].dropna()
    next_order = int(valid.max()) + 1 if not valid.empty else 1

    missing = entries.loc[entries["sequence_order"].isna()]
    for _, row in missing.iterrows():
        _set_model_element_sequence(
            str(row["element_type"]),
            str(row["element_id"]),
            next_order,
        )
        next_order += 1

    normalize_model_sequence(process_id)


def _set_model_element_sequence(element_type: str, element_id: str, sequence_order: int) -> None:
    """Setzt model element Reihenfolge im aktuellen Zustand."""
    if element_type == "direct":
        mask = st.session_state.direct_usages["usage_id"].astype(str) == str(element_id)
        st.session_state.direct_usages.loc[mask, "sequence_order"] = int(sequence_order)
    elif element_type == "block":
        mask = st.session_state.blocks["block_id"].astype(str) == str(element_id)
        st.session_state.blocks.loc[mask, "sequence_order"] = int(sequence_order)
    else:
        raise ValueError(f"Unbekannter Modellbausteintyp: {element_type}")


def _migrate_model_sequences() -> None:
    """Überführt ältere Modellierungsdaten in die aktuelle Reihenfolgenlogik."""
    process_ids = set(st.session_state.direct_usages.get("process_id", pd.Series(dtype=str)).dropna().astype(str))
    process_ids.update(st.session_state.blocks.get("process_id", pd.Series(dtype=str)).dropna().astype(str))
    for process_id in process_ids:
        normalize_model_sequence(process_id)
