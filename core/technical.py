"""Berechnet rekursive technische Zerlegungen von Komponenten.

Autor: Udo Schmidt
"""

from __future__ import annotations

from math import prod

import pandas as pd

from core.calculations import probability_of_unavailability, series_probability


PROBABILITY_COLUMNS = {
    "A": "probability_a",
    "C": "probability_c",
    "I": "probability_i",
    "Au": "probability_au",
}

VALID_RELATION_TYPES = {"direct", "redundancy", "weighted"}


def direct_probability(component: pd.Series, goal: str) -> float:
    """Liefert die direkt eingegebene Probability einer Komponente."""
    if goal == "A":
        return probability_of_unavailability(
            float(component["failure_rate"]),
            float(component["repair_rate"]),
        )
    return float(component[PROBABILITY_COLUMNS[goal]])


def effective_probability(
    component_id: str,
    goal: str,
    components: pd.DataFrame,
    technical_decompositions: pd.DataFrame,
    technical_members: pd.DataFrame,
    *,
    _stack: tuple[str, ...] = (),
) -> float:
    """Berechnet die wirksame Probability einer Komponente rekursiv."""
    component_id = str(component_id)
    if component_id in _stack:
        path = " -> ".join((*_stack, component_id))
        raise ValueError(f"Zyklische technische Zerlegung erkannt: {path}.")

    component_rows = components.loc[
        components["component_id"].astype(str) == component_id
    ]
    if component_rows.empty:
        raise ValueError(f"Komponente {component_id} wurde nicht gefunden.")
    component = component_rows.iloc[0]

    decomposition_rows = technical_decompositions.loc[
        technical_decompositions["parent_component_id"].astype(str) == component_id
    ]
    if decomposition_rows.empty:
        return direct_probability(component, goal)

    decomposition = decomposition_rows.iloc[0]
    relation_type = str(decomposition["relation_type"])
    if relation_type not in VALID_RELATION_TYPES:
        raise ValueError(f"Unbekannte technische Verknüpfung: {relation_type}.")

    members = technical_members.loc[
        technical_members["parent_component_id"].astype(str) == component_id
    ].copy()
    if "sort_order" in members.columns:
        members = members.sort_values("sort_order", kind="stable")
    if len(members) < 2:
        raise ValueError(
            f"Die technische Zerlegung von {component_id} benötigt mindestens zwei Unterkomponenten."
        )

    probabilities = [
        effective_probability(
            str(member["child_component_id"]),
            goal,
            components,
            technical_decompositions,
            technical_members,
            _stack=(*_stack, component_id),
        )
        for _, member in members.iterrows()
    ]

    if relation_type == "direct":
        return series_probability(probabilities)

    if relation_type == "redundancy":
        if goal == "A":
            return prod(probabilities)
        return series_probability(probabilities)

    weights = pd.to_numeric(members["weight"], errors="coerce")
    if weights.isna().any() or (weights < 0).any():
        raise ValueError(f"Ungültige Gewichte in der technischen Zerlegung von {component_id}.")
    if abs(float(weights.sum()) - 1.0) > 1e-6:
        raise ValueError(
            f"Die Gewichte der technischen Zerlegung von {component_id} müssen zusammen 100 % ergeben."
        )
    return sum(float(weight) * probability for weight, probability in zip(weights, probabilities))


def recalculate_component_probabilities(
    components: pd.DataFrame,
    technical_decompositions: pd.DataFrame,
    technical_members: pd.DataFrame,
) -> pd.DataFrame:
    """Aktualisiert die gespeicherten effektiven Probabilities aller Komponenten."""
    result = components.copy()
    if result.empty:
        return result

    parent_ids = set(
        technical_decompositions.get("parent_component_id", pd.Series(dtype=str))
        .dropna()
        .astype(str)
    )

    if "probability_mode" not in result.columns:
        result["probability_mode"] = "direct"

    for suffix in ("c", "i", "au"):
        raw_column = f"direct_probability_{suffix}"
        effective_column = f"probability_{suffix}"
        if raw_column not in result.columns:
            result[raw_column] = result[effective_column]
        missing = result[raw_column].isna()
        result.loc[missing, raw_column] = result.loc[missing, effective_column]

    # Zuerst werden alle direkt bewerteten Komponenten auf ihre unveränderten
    # Eingabewerte zurückgesetzt. Das ist wichtig, wenn eine frühere Zerlegung
    # entfernt wurde und die Komponente nun wieder direkt bewertet wird.
    for index, row in result.iterrows():
        component_id = str(row["component_id"])
        if component_id in parent_ids:
            continue
        result.at[index, "probability_mode"] = "direct"
        result.at[index, "probability_a"] = direct_probability(row, "A")
        result.at[index, "probability_c"] = float(result.at[index, "direct_probability_c"])
        result.at[index, "probability_i"] = float(result.at[index, "direct_probability_i"])
        result.at[index, "probability_au"] = float(result.at[index, "direct_probability_au"])

    # Anschließend werden alle übergeordneten Komponenten rekursiv aus ihrer
    # technischen Unterstruktur bestimmt.
    for index, row in result.iterrows():
        component_id = str(row["component_id"])
        if component_id not in parent_ids:
            continue
        result.at[index, "probability_mode"] = "derived"
        for goal, column in PROBABILITY_COLUMNS.items():
            result.at[index, column] = effective_probability(
                component_id,
                goal,
                result,
                technical_decompositions,
                technical_members,
            )

    return result


def would_create_cycle(
    parent_component_id: str,
    child_component_id: str,
    technical_members: pd.DataFrame,
) -> bool:
    """Prüft, ob eine neue Parent-Child-Kante einen Zyklus erzeugen würde."""
    parent = str(parent_component_id)
    child = str(child_component_id)
    if parent == child:
        return True

    adjacency: dict[str, set[str]] = {}
    for _, row in technical_members.iterrows():
        adjacency.setdefault(str(row["parent_component_id"]), set()).add(
            str(row["child_component_id"])
        )

    stack = [child]
    visited: set[str] = set()
    while stack:
        current = stack.pop()
        if current == parent:
            return True
        if current in visited:
            continue
        visited.add(current)
        stack.extend(adjacency.get(current, ()))
    return False


def validate_no_cycles(technical_members: pd.DataFrame) -> None:
    """Validiert den gesamten technischen Zerlegungsgraphen auf Zyklen."""
    adjacency: dict[str, set[str]] = {}
    for _, row in technical_members.iterrows():
        adjacency.setdefault(str(row["parent_component_id"]), set()).add(
            str(row["child_component_id"])
        )

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            raise ValueError("Die technische Zerlegung enthält einen Zyklus.")
        if node in visited:
            return
        visiting.add(node)
        for child in adjacency.get(node, ()):
            visit(child)
        visiting.remove(node)
        visited.add(node)

    for node in set(adjacency):
        visit(node)

RELATION_LABELS = {
    "direct": "Direkte Abhängigkeit",
    "redundancy": "Redundanz",
    "weighted": "Gewichteter funktionaler Anteil",
}


def technical_relation_label(relation_type: str) -> str:
    """Liefert die Bezeichnung einer technischen Verknüpfungsform."""
    return RELATION_LABELS.get(str(relation_type), str(relation_type))


def technical_children(
    parent_component_id: str,
    technical_members: pd.DataFrame,
) -> pd.DataFrame:
    """Liefert die Unterkomponenten einer technischen Zerlegung in stabiler Reihenfolge."""
    if technical_members.empty:
        return technical_members.copy()
    rows = technical_members.loc[
        technical_members["parent_component_id"].astype(str) == str(parent_component_id)
    ].copy()
    if "sort_order" in rows.columns:
        rows = rows.sort_values("sort_order", kind="stable")
    return rows.reset_index(drop=True)


def technical_descendant_ids(
    root_component_ids: list[str] | tuple[str, ...] | set[str],
    technical_members: pd.DataFrame,
    *,
    include_roots: bool = True,
) -> list[str]:
    """Ermittelt rekursiv alle zu den Wurzelkomponenten gehörenden technischen Komponenten."""
    adjacency: dict[str, list[str]] = {}
    for parent_id, group in technical_members.groupby("parent_component_id", sort=False):
        ordered = group.copy()
        if "sort_order" in ordered.columns:
            ordered = ordered.sort_values("sort_order", kind="stable")
        adjacency[str(parent_id)] = ordered["child_component_id"].astype(str).tolist()

    result: list[str] = []
    seen: set[str] = set()

    def visit(component_id: str) -> None:
        if component_id in seen:
            return
        seen.add(component_id)
        result.append(component_id)
        for child_id in adjacency.get(component_id, []):
            visit(child_id)

    roots = [str(value) for value in root_component_ids]
    for root_id in roots:
        visit(root_id)

    if include_roots:
        return result
    root_set = set(roots)
    return [component_id for component_id in result if component_id not in root_set]


def technical_decomposition_postorder(
    root_component_ids: list[str] | tuple[str, ...] | set[str],
    technical_decompositions: pd.DataFrame,
    technical_members: pd.DataFrame,
) -> list[str]:
    """Liefert technisch zerlegte Komponenten bottom-up, also Kinder vor ihren Eltern."""
    parent_ids = set(
        technical_decompositions.get("parent_component_id", pd.Series(dtype=str))
        .dropna()
        .astype(str)
    )
    result: list[str] = []
    seen: set[str] = set()

    def visit(component_id: str) -> None:
        component_id = str(component_id)
        if component_id in seen:
            return
        seen.add(component_id)
        for _, member in technical_children(component_id, technical_members).iterrows():
            child_id = str(member["child_component_id"])
            if child_id in parent_ids:
                visit(child_id)
        if component_id in parent_ids:
            result.append(component_id)

    for root_id in root_component_ids:
        visit(str(root_id))
    return result


def technical_decomposition_roots(
    process_component_ids: list[str] | tuple[str, ...] | set[str],
    technical_decompositions: pd.DataFrame,
) -> list[str]:
    """Liefert die auf Prozessebene verwendeten Komponenten, die technisch zerlegt sind."""
    parent_ids = set(
        technical_decompositions.get("parent_component_id", pd.Series(dtype=str))
        .dropna()
        .astype(str)
    )
    return [str(component_id) for component_id in process_component_ids if str(component_id) in parent_ids]
