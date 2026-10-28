"""Berechnet zusätzliche Kennzahlen für die Ergebnisübersicht.

Autor: Udo Schmidt
"""

from __future__ import annotations


from math import fsum, isfinite

import pandas as pd


GOAL_ORDER = ["A", "C", "I", "Au"]

GOAL_LABELS = {
    "A": "Av – Availability",
    "C": "Conf – Confidentiality",
    "I": "Int – Integrity",
    "Au": "Au – Authenticity",
}


def total_risk(goal_results: pd.DataFrame) -> float:
    """Addiert die vier bereits berechneten Risikowerte ohne erneute Modellbewertung."""
    if not {"goal", "risk"}.issubset(goal_results.columns):
        raise ValueError("Für das Gesamtrisiko werden Schutzziel und Risikowert benötigt.")

    goals = goal_results["goal"].astype(str).tolist()
    if len(goals) != len(GOAL_ORDER) or set(goals) != set(GOAL_ORDER):
        raise ValueError("Der Gesamtrisikowert benötigt jedes der vier Schutzziele genau einmal.")

    risks = goal_results["risk"].astype(float).tolist()
    if not all(isfinite(risk) for risk in risks):
        raise ValueError("Ungültiger Risikowert in der Gesamtrisikoaggregation.")
    return fsum(risks)


def process_total_risks(processes: pd.DataFrame) -> pd.DataFrame:
    """Liefert einen Gesamtrisikowert pro Prozessschritt in ursprünglicher Reihenfolge."""
    columns = ["process_id", "process_name", "total_risk"]
    if processes.empty:
        return pd.DataFrame(columns=columns)
    if not {"process_id", "process_name", "goal", "risk"}.issubset(processes.columns):
        raise ValueError("Prozesswerte für die Gesamtrisikoaggregation unvollständig.")

    rows = []
    for process_id, group in processes.groupby("process_id", sort=False):
        rows.append({
            "process_id": str(process_id),
            "process_name": str(group["process_name"].iloc[0]),
            "total_risk": total_risk(group),
        })
    return pd.DataFrame(rows, columns=columns)


def business_dashboard_kpis(
    business: pd.DataFrame,
    processes: pd.DataFrame | None = None,
) -> dict[str, object]:
    """Liefert die vier Schutzzielrisiken und den jährlichen Gesamtrisikowert."""
    ordered = _ordered_business(business)
    goal_risks = {
        str(row.goal): float(row.risk)
        for row in ordered.itertuples()
    }

    result: dict[str, object] = {
        "goal_risks": goal_risks,
        "total_risk": total_risk(ordered),
    }

    if processes is not None and not processes.empty:
        hotspot = processes.loc[processes["risk"].astype(float).idxmax()]
        result.update(
            {
                "top_process_id": str(hotspot["process_id"]),
                "top_process_name": str(hotspot["process_name"]),
                "top_process_goal": str(hotspot["goal"]),
                "top_process_risk": float(hotspot["risk"]),
            }
        )

    return result


def _ordered_business(business: pd.DataFrame) -> pd.DataFrame:
    """Liefert die Businesswerte in der vorgesehenen Reihenfolge."""
    required = {"goal", "probability", "impact", "risk"}
    missing = required.difference(business.columns)
    if missing:
        raise ValueError(
            "Businesswerte unvollständig: "
            + ", ".join(sorted(missing))
        )

    ordered = business.copy()
    ordered["goal"] = ordered["goal"].astype(str)
    ordered["_order"] = ordered["goal"].map(
        {goal: index for index, goal in enumerate(GOAL_ORDER)}
    )

    if ordered["_order"].isna().any():
        unknown = ordered.loc[ordered["_order"].isna(), "goal"].tolist()
        raise ValueError(f"Unbekannte Schutzziele: {unknown}")

    ordered = ordered.sort_values("_order").drop(columns="_order")

    if ordered["goal"].duplicated().any():
        raise ValueError("Schutzziele in den Businesswerten mehrfach vorhanden.")

    present = set(ordered["goal"])
    missing_goals = [goal for goal in GOAL_ORDER if goal not in present]
    if missing_goals:
        raise ValueError(
            "Fehlende Schutzziele: " + ", ".join(missing_goals)
        )

    return ordered
