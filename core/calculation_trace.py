"""Bereitet die einzelnen Rechenschritte für Blöcke, Prozesse und das Businessobjekt nachvollziehbar auf.

Autor: Udo Schmidt
"""

from __future__ import annotations


import pandas as pd

from core.engine import (
    calculate_block,
    calculate_business_contributions,
    calculate_business_results,
    calculate_process_contributions,
    component_probability,
)
from core.calculations import process_result


GOALS = {
    "A": ("probability_a", "impact_a"),
    "C": ("probability_c", "impact_c"),
    "I": ("probability_i", "impact_i"),
    "Au": ("probability_au", "impact_au"),
}


def block_trace(
    block_id: str,
    goal: str,
    components: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> dict[str, object]:
    """Erzeugt die nachvollziehbaren Rechenschritte für einen Zwischenblock."""
    block_rows = blocks.loc[
        blocks["block_id"].astype(str) == str(block_id)
    ]
    if block_rows.empty:
        raise ValueError(f"Block {block_id} wurde nicht gefunden.")

    block = block_rows.iloc[0]
    members = block_members.loc[
        block_members["block_id"].astype(str) == str(block_id)
    ].copy()
    if members.empty:
        raise ValueError(f"Block {block_id} enthält keine Komponenten.")

    _, impact_column = GOALS[goal]
    member_rows: list[dict[str, object]] = []

    for _, member in members.iterrows():
        component_rows = components.loc[
            components["component_id"].astype(str)
            == str(member["component_id"])
        ]
        if component_rows.empty:
            raise ValueError(
                f"Komponente {member['component_id']} wurde nicht gefunden."
            )
        component = component_rows.iloc[0]
        probability = component_probability(component, goal)
        impact = float(member[impact_column])
        weight = (
            float(member["weight"])
            if pd.notna(member["weight"])
            else 0.0
        )

        member_rows.append(
            {
                "component_id": str(component["component_id"]),
                "component_name": str(component["name"]),
                "probability": probability,
                "impact": impact,
                "weight": weight,
                "weighted_probability_term": weight * probability,
                "weighted_risk_term": weight * impact * probability,
            }
        )

    result = calculate_block(
        str(block_id),
        components,
        blocks,
        block_members,
    )[goal]

    return {
        "block_id": str(block["block_id"]),
        "block_name": str(block["name"]),
        "block_type": str(block["block_type"]),
        "process_id": str(block["process_id"]),
        "goal": goal,
        "members": member_rows,
        "result": result,
    }


def process_trace(
    process_id: str,
    goal: str,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> dict[str, object]:
    """Erzeugt die nachvollziehbaren Rechenschritte für einen Prozessschritt."""
    contributions = calculate_process_contributions(
        process_id,
        components,
        direct_usages,
        blocks,
        block_members,
    )
    contributions = contributions.loc[
        contributions["goal"] == goal
    ].copy()

    entries = [
        {
            "probability": float(row.probability),
            "impact": float(row.impact),
            "risk": float(row.risk),
        }
        for row in contributions.itertuples()
    ]
    result = process_result(entries)

    return {
        "process_id": str(process_id),
        "goal": goal,
        "contributions": contributions,
        "result": result,
    }


def business_trace(
    goal: str,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> dict[str, object]:
    """Erzeugt die nachvollziehbaren Rechenschritte der Business-Aggregation."""
    contributions = calculate_business_contributions(
        components,
        direct_usages,
        blocks,
        block_members,
    )
    contributions = contributions.loc[
        contributions["goal"] == goal
    ].copy()

    result_rows = calculate_business_results(
        components,
        direct_usages,
        blocks,
        block_members,
    )
    result = result_rows.loc[result_rows["goal"] == goal].iloc[0]

    direct_usage_contexts: dict[str, list[dict[str, object]]] = {}
    _, impact_column = GOALS[goal]

    for component_id, usages in direct_usages.groupby("component_id"):
        contexts: list[dict[str, object]] = []
        for _, usage in usages.iterrows():
            contexts.append(
                {
                    "usage_id": str(usage["usage_id"]),
                    "process_id": str(usage["process_id"]),
                    "impact": float(usage[impact_column]),
                }
            )
        direct_usage_contexts[str(component_id)] = contexts

    return {
        "goal": goal,
        "contributions": contributions,
        "result": {
            "probability": float(result["probability"]),
            "impact": float(result["impact"]),
            "risk": float(result["risk"]),
        },
        "direct_usage_contexts": direct_usage_contexts,
    }


def technical_decomposition_trace(
    component_id: str,
    components: pd.DataFrame,
    technical_decompositions: pd.DataFrame,
    technical_members: pd.DataFrame,
    *,
    _stack: tuple[str, ...] = (),
) -> dict[str, object]:
    """Bereitet eine technische Zerlegung rekursiv für Anzeige und Bericht auf."""
    from core.technical import (
        effective_probability,
        technical_children,
        technical_relation_label,
    )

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
    relation_type = None
    if not decomposition_rows.empty:
        relation_type = str(decomposition_rows.iloc[0]["relation_type"])

    probabilities = {
        goal: effective_probability(
            component_id,
            goal,
            components,
            technical_decompositions,
            technical_members,
        )
        for goal in GOALS
    }

    members: list[dict[str, object]] = []
    if relation_type is not None:
        for _, member in technical_children(component_id, technical_members).iterrows():
            child_id = str(member["child_component_id"])
            weight = (
                float(member["weight"])
                if pd.notna(member.get("weight"))
                else None
            )
            members.append(
                {
                    "child_component_id": child_id,
                    "weight": weight,
                    "trace": technical_decomposition_trace(
                        child_id,
                        components,
                        technical_decompositions,
                        technical_members,
                        _stack=(*_stack, component_id),
                    ),
                }
            )

    return {
        "component_id": component_id,
        "component_name": str(component["name"]),
        "relation_type": relation_type,
        "relation_label": (
            technical_relation_label(relation_type)
            if relation_type is not None
            else "Direkte Eingabe"
        ),
        "probability_mode": str(component.get("probability_mode", "direct") or "direct"),
        "failure_rate": float(component["failure_rate"]),
        "repair_rate": float(component["repair_rate"]),
        "probabilities": probabilities,
        "members": members,
    }
