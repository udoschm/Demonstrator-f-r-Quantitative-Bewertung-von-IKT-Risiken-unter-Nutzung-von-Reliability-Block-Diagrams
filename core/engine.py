"""Führt die Bottom-up-Berechnung von Komponenten über Prozesswerte bis zum Businesswert aus.

Autor: Udo Schmidt
"""

from __future__ import annotations

from math import prod

import pandas as pd

from core.calculations import (
    probability_of_unavailability,
    process_result,
    redundancy_availability,
    redundancy_cia_two_components,
    risk,
    weighted_block,
)


GOALS = {
    "A": ("probability_a", "impact_a"),
    "C": ("probability_c", "impact_c"),
    "I": ("probability_i", "impact_i"),
    "Au": ("probability_au", "impact_au"),
}


# Direkte Komponenten werden zuerst einzeln für alle vier Schutzziele bewertet.
def calculate_direct_usage(
    usage: pd.Series,
    components: pd.DataFrame,
) -> dict[str, dict[str, float]]:
    """Berechnet Probability, Impact und Risikowert einer direkten Komponentennutzung."""
    component = _component_row(components, str(usage["component_id"]))
    result: dict[str, dict[str, float]] = {}

    for goal, (probability_column, impact_column) in GOALS.items():
        probability = component_probability(component, goal)
        impact = float(usage[impact_column])
        result[goal] = {
            "probability": probability,
            "impact": impact,
            "risk": risk(impact, probability),
        }

    return result


# Z-Blöcke fassen gewichtete oder redundante Komponenten zu einem Ergebnis zusammen.
def calculate_block(
    block_id: str,
    components: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> dict[str, dict[str, float]]:
    """Berechnet einen gewichteten oder redundanten Zwischenblock für alle Schutzziele."""
    block_rows = blocks.loc[blocks["block_id"] == block_id]
    if block_rows.empty:
        raise ValueError(f"Block {block_id} wurde nicht gefunden.")

    block = block_rows.iloc[0]
    members = block_members.loc[block_members["block_id"] == block_id].copy()
    if members.empty:
        raise ValueError(f"Block {block_id} enthält keine Komponenten.")
    if members["component_id"].astype(str).duplicated().any():
        duplicate = members.loc[
            members["component_id"].astype(str).duplicated(keep=False),
            "component_id",
        ].astype(str).iloc[0]
        raise ValueError(
            f"Komponente {duplicate} ist im Block {block_id} mehrfach enthalten."
        )

    result: dict[str, dict[str, float]] = {}

    for goal, (probability_column, impact_column) in GOALS.items():
        probabilities: list[float] = []
        impacts: list[float] = []
        weights: list[float] = []

        for _, member in members.iterrows():
            component = _component_row(components, str(member["component_id"]))
            probabilities.append(component_probability(component, goal))
            impacts.append(float(member[impact_column]))
            weights.append(float(member["weight"]) if pd.notna(member["weight"]) else 0.0)

        if block["block_type"] == "weighted":
            result[goal] = weighted_block(probabilities, impacts, weights)
        elif block["block_type"] == "redundancy":
            if goal == "A":
                result[goal] = redundancy_availability(probabilities, impacts)
            else:
                result[goal] = redundancy_cia_two_components(probabilities, impacts)
        else:
            raise ValueError(f"Unbekannter Blocktyp: {block['block_type']}")

    return result


# Auf Prozessebene werden direkte Komponenten und bereits berechnete Z-Blöcke zusammengeführt.
def calculate_process_results(
    processes: pd.DataFrame,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> pd.DataFrame:
    """Berechnet die aggregierten Werte aller Prozessschritte."""
    _assert_unique_component_usage_per_process(direct_usages, block_members)
    rows: list[dict] = []

    for _, process in processes.sort_values("sort_order").iterrows():
        process_id = str(process["process_id"])
        entries_by_goal: dict[str, list[dict[str, float]]] = {goal: [] for goal in GOALS}

        usages = direct_usages.loc[direct_usages["process_id"] == process_id]
        for _, usage in usages.iterrows():
            usage_result = calculate_direct_usage(usage, components)
            for goal in GOALS:
                entries_by_goal[goal].append(usage_result[goal])

        process_blocks = blocks.loc[blocks["process_id"] == process_id]
        for _, block in process_blocks.iterrows():
            block_result = calculate_block(
                str(block["block_id"]),
                components,
                blocks,
                block_members,
            )
            for goal in GOALS:
                entries_by_goal[goal].append(block_result[goal])

        for goal in GOALS:
            aggregated = process_result(entries_by_goal[goal])
            rows.append(
                {
                    "process_id": process_id,
                    "process_name": process["name"],
                    "goal": goal,
                    **aggregated,
                }
            )

    return pd.DataFrame(rows)


# Auf Business-Ebene werden mehrfach verwendete Bausteine eindeutig berücksichtigt.
def calculate_business_results(
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> pd.DataFrame:
    """
    Business-Aggregation nach eindeutigen direkt wirksamen Komponenten und Z-Blöcken.

    Direkte Komponenten werden über alle Prozessverwendungen nach Impact zusammengeführt;
    ihre Probability wird nur einmal verwendet. Z-Blöcke werden als fertige Bausteine gezählt.
    Die eindeutige Menge entspricht der in der Methodik verwendeten Menge U_B.
    """
    _assert_unique_component_usage_per_process(direct_usages, block_members)
    rows: list[dict] = []

    for goal, (probability_column, impact_column) in GOALS.items():
        business_entries: list[dict[str, float]] = []

        if not direct_usages.empty:
            for component_id, usages in direct_usages.groupby("component_id"):
                component = _component_row(components, str(component_id))
                probability = component_probability(component, goal)
                total_impact = float(usages[impact_column].astype(float).sum())
                business_entries.append(
                    {
                        "probability": probability,
                        "impact": total_impact,
                        "risk": total_impact * probability,
                    }
                )

        for _, block in blocks.iterrows():
            block_result = calculate_block(
                str(block["block_id"]),
                components,
                blocks,
                block_members,
            )[goal]
            business_entries.append(block_result)

        if business_entries:
            probability = 1.0 - prod(1.0 - entry["probability"] for entry in business_entries)
            total_risk = sum(entry["risk"] for entry in business_entries)
            impact = total_risk / probability if probability > 0 else float("nan")
        else:
            probability = total_risk = 0.0
            impact = float("nan")

        rows.append(
            {
                "goal": goal,
                "probability": probability,
                "impact": impact,
                "risk": total_risk,
            }
        )

    return pd.DataFrame(rows)


def component_probability(component: pd.Series, goal: str) -> float:
    """Liefert die für die Berechnung wirksame Probability der Komponente.

    Direkt bewertete Komponenten verwenden für Availability λ und μ. Bei technisch
    zerlegten Komponenten sind die rekursiv berechneten Probabilities bereits in den
    Probability-Feldern gespeichert und werden für alle vier Schutzziele übernommen.
    """
    probability_column, _ = GOALS[goal]
    mode = str(component.get("probability_mode", "direct") or "direct")
    if mode == "derived":
        return float(component[probability_column])
    if goal == "A":
        return probability_of_unavailability(
            float(component["failure_rate"]),
            float(component["repair_rate"]),
        )
    return float(component[probability_column])


def _assert_unique_component_usage_per_process(
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Stellt sicher, dass eine Komponente innerhalb eines Prozessschritts nur einmal verwendet wird."""
    frames: list[pd.DataFrame] = []
    if not direct_usages.empty:
        direct = direct_usages[["process_id", "component_id"]].copy()
        frames.append(direct)
    if not block_members.empty:
        members = block_members[["process_id", "component_id"]].copy()
        frames.append(members)
    if not frames:
        return

    combined = pd.concat(frames, ignore_index=True).astype(str)
    duplicate_mask = combined.duplicated(
        subset=["process_id", "component_id"],
        keep=False,
    )
    if duplicate_mask.any():
        row = combined.loc[duplicate_mask].iloc[0]
        raise ValueError(
            "Komponente "
            f"{row['component_id']} wird im Prozess {row['process_id']} "
            "mehrfach verwendet. Jede Komponente darf je Prozess nur einmal "
            "direkt oder innerhalb eines Z-Blocks vorkommen."
        )


def _component_row(components: pd.DataFrame, component_id: str) -> pd.Series:
    """Liefert den Datensatz einer Komponente anhand ihrer ID."""
    rows = components.loc[components["component_id"] == component_id]
    if rows.empty:
        raise ValueError(f"Komponente {component_id} wurde nicht gefunden.")
    return rows.iloc[0]


def calculate_process_contributions(
    process_id: str,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> pd.DataFrame:
    """Liefert die einzelnen direkt wirksamen Beiträge eines Prozessschritts."""
    _assert_unique_component_usage_per_process(direct_usages, block_members)
    rows: list[dict] = []

    usages = direct_usages.loc[direct_usages["process_id"].astype(str) == str(process_id)]
    for _, usage in usages.iterrows():
        component = _component_row(components, str(usage["component_id"]))
        result = calculate_direct_usage(usage, components)
        for goal in GOALS:
            rows.append(
                {
                    "process_id": str(process_id),
                    "element_type": "Direkte Komponente",
                    "element_id": str(component["component_id"]),
                    "element_name": str(component["name"]),
                    "goal": goal,
                    **result[goal],
                }
            )

    process_blocks = blocks.loc[blocks["process_id"].astype(str) == str(process_id)]
    for _, block in process_blocks.iterrows():
        result = calculate_block(
            str(block["block_id"]),
            components,
            blocks,
            block_members,
        )
        for goal in GOALS:
            rows.append(
                {
                    "process_id": str(process_id),
                    "element_type": "Z-Block",
                    "element_id": str(block["block_id"]),
                    "element_name": str(block["name"]),
                    "goal": goal,
                    **result[goal],
                }
            )

    return pd.DataFrame(rows)


def calculate_business_contributions(
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> pd.DataFrame:
    """
    Liefert die Business-Beiträge je eindeutigem direkt wirksamen Baustein.

    Bei direkten Komponenten werden die Impacts aus allen Prozessverwendungen addiert,
    während die Probability nur einmal angesetzt wird.
    """
    _assert_unique_component_usage_per_process(direct_usages, block_members)
    rows: list[dict] = []

    for goal, (probability_column, impact_column) in GOALS.items():
        if not direct_usages.empty:
            for component_id, usages in direct_usages.groupby("component_id"):
                component = _component_row(components, str(component_id))
                probability = component_probability(component, goal)
                total_impact = float(usages[impact_column].astype(float).sum())
                rows.append(
                    {
                        "element_type": "Direkte Komponente",
                        "element_id": str(component_id),
                        "element_name": str(component["name"]),
                        "goal": goal,
                        "probability": probability,
                        "impact": total_impact,
                        "risk": total_impact * probability,
                        "uses": int(len(usages)),
                    }
                )

        for _, block in blocks.iterrows():
            result = calculate_block(
                str(block["block_id"]),
                components,
                blocks,
                block_members,
            )[goal]
            rows.append(
                {
                    "element_type": "Z-Block",
                    "element_id": str(block["block_id"]),
                    "element_name": str(block["name"]),
                    "goal": goal,
                    **result,
                    "uses": 1,
                }
            )

    return pd.DataFrame(rows)
