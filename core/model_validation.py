"""Prüft das aktuelle Modell auf fachliche und strukturelle Fehler oder Auffälligkeiten.

Autor: Udo Schmidt
"""

from __future__ import annotations

from math import isclose

import pandas as pd


SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}


def validate_model(
    *,
    business_name: str,
    components: pd.DataFrame,
    processes: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_decompositions: pd.DataFrame | None = None,
    technical_members: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Führt fachliche und strukturelle Plausibilitätsprüfungen aus."""
    findings: list[dict] = []
    technical_decompositions = technical_decompositions if technical_decompositions is not None else pd.DataFrame(
        columns=["parent_component_id", "relation_type"]
    )
    technical_members = technical_members if technical_members is not None else pd.DataFrame(
        columns=["parent_component_id", "child_component_id", "weight", "sort_order"]
    )

    if not business_name.strip():
        _add(findings, "warning", "Projekt", "Businessobjekt ist noch nicht benannt.")

    if components.empty:
        _add(findings, "error", "Komponenten", "Es sind noch keine technischen Komponenten angelegt.")
    if processes.empty:
        _add(findings, "error", "Prozesse", "Es sind noch keine Prozessschritte angelegt.")

    component_ids = set(components.get("component_id", pd.Series(dtype=str)).astype(str))
    process_ids = set(processes.get("process_id", pd.Series(dtype=str)).astype(str))
    block_ids = set(blocks.get("block_id", pd.Series(dtype=str)).astype(str))

    _check_components(findings, components)
    _check_processes(findings, processes, direct_usages, blocks)
    _check_references(
        findings,
        component_ids,
        process_ids,
        block_ids,
        direct_usages,
        blocks,
        block_members,
    )
    _check_blocks(findings, blocks, block_members)
    _check_technical_decompositions(
        findings,
        components,
        technical_decompositions,
        technical_members,
        direct_usages,
        block_members,
    )
    _check_duplicate_usage(findings, direct_usages, block_members)
    _check_impacts(findings, direct_usages, block_members)
    _check_sequences(findings, processes, direct_usages, blocks)
    _check_unused_components(
        findings, components, direct_usages, block_members, technical_members
    )

    if not findings:
        findings.append(
            {
                "severity": "ok",
                "category": "Modell",
                "entity": "",
                "message": "Keine Auffälligkeiten gefunden.",
            }
        )

    result = pd.DataFrame(findings)
    if "severity" in result.columns:
        result["_order"] = result["severity"].map({**SEVERITY_ORDER, "ok": 3}).fillna(9)
        result = result.sort_values(["_order", "category", "entity"]).drop(columns=["_order"])
    return result.reset_index(drop=True)


def validation_counts(findings: pd.DataFrame) -> dict[str, int]:
    """Zählt die Prüfhinweise getrennt nach Fehlern, Warnungen und Informationen."""
    if findings.empty:
        return {"error": 0, "warning": 0, "info": 0, "ok": 0}
    counts = findings["severity"].value_counts().to_dict()
    return {
        "error": int(counts.get("error", 0)),
        "warning": int(counts.get("warning", 0)),
        "info": int(counts.get("info", 0)),
        "ok": int(counts.get("ok", 0)),
    }


def _check_components(findings: list[dict], components: pd.DataFrame) -> None:
    """Prüft die Komponenten auf gültige und konsistente Werte."""
    for _, row in components.iterrows():
        component_id = str(row.get("component_id", ""))
        name = str(row.get("name", ""))
        entity = f"{component_id} · {name}".strip(" ·")

        probabilities = {
            "A": row.get("probability_a"),
            "C": row.get("probability_c"),
            "I": row.get("probability_i"),
            "Au": row.get("probability_au"),
        }
        for goal, raw in probabilities.items():
            value = _float_or_none(raw)
            if value is None or not 0 <= value <= 1:
                _add(findings, "error", "Komponenten", f"Probability {goal} ist ungültig.", entity)
            elif value in {0.0, 1.0}:
                _add(
                    findings,
                    "info",
                    "Komponenten",
                    f"Probability {goal} liegt exakt bei {value * 100:.0f} %. Bitte fachlich prüfen.",
                    entity,
                )

        failure_rate = _float_or_none(row.get("failure_rate"))
        repair_rate = _float_or_none(row.get("repair_rate"))
        probability_a = _float_or_none(row.get("probability_a"))
        probability_mode = str(row.get("probability_mode", "direct") or "direct")
        if (
            probability_mode != "derived"
            and failure_rate is not None
            and repair_rate is not None
            and repair_rate > 0
            and probability_a is not None
        ):
            expected = failure_rate / (failure_rate + repair_rate)
            if not isclose(expected, probability_a, rel_tol=1e-8, abs_tol=1e-10):
                _add(
                    findings,
                    "warning",
                    "Komponenten",
                    (
                        "Gespeicherter P_Av-Wert weicht von λ / (λ + μ) ab. "
                        "Für die Berechnung wird immer der aus λ und μ abgeleitete Wert verwendet."
                    ),
                    entity,
                )


def _check_processes(
    findings: list[dict],
    processes: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
) -> None:
    """Prüft die Prozesse auf gültige und konsistente Werte."""
    for _, process in processes.iterrows():
        process_id = str(process["process_id"])
        modeled = (
            (direct_usages.get("process_id", pd.Series(dtype=str)).astype(str) == process_id).any()
            or (blocks.get("process_id", pd.Series(dtype=str)).astype(str) == process_id).any()
        )
        if not modeled:
            _add(
                findings,
                "warning",
                "Prozesse",
                "Prozess besitzt noch keinen modellierten technischen Baustein.",
                f"{process_id} · {process['name']}",
            )


def _check_references(
    findings: list[dict],
    component_ids: set[str],
    process_ids: set[str],
    block_ids: set[str],
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Prüft die Referenzen zwischen den Modelldaten auf gültige und konsistente Werte."""
    for _, row in direct_usages.iterrows():
        usage_id = str(row["usage_id"])
        if str(row["component_id"]) not in component_ids:
            _add(findings, "error", "Referenzen", "Referenzierte Komponente existiert nicht.", usage_id)
        if str(row["process_id"]) not in process_ids:
            _add(findings, "error", "Referenzen", "Referenzierter Prozess existiert nicht.", usage_id)

    for _, row in blocks.iterrows():
        if str(row["process_id"]) not in process_ids:
            _add(findings, "error", "Referenzen", "Prozess des Z-Blocks existiert nicht.", str(row["block_id"]))

    for _, row in block_members.iterrows():
        block_id = str(row["block_id"])
        if block_id not in block_ids:
            _add(findings, "error", "Referenzen", "Zugehöriger Z-Block existiert nicht.", block_id)
        if str(row["component_id"]) not in component_ids:
            _add(findings, "error", "Referenzen", "Komponente des Z-Blocks existiert nicht.", block_id)


def _check_blocks(findings: list[dict], blocks: pd.DataFrame, block_members: pd.DataFrame) -> None:
    """Prüft Blöcke auf gültige und konsistente Werte."""
    for _, block in blocks.iterrows():
        block_id = str(block["block_id"])
        members = block_members.loc[block_members["block_id"].astype(str) == block_id]
        block_type = str(block["block_type"])

        if block_type == "weighted":
            if len(members) < 2:
                _add(findings, "error", "Z-Blöcke", "Gewichteter Block benötigt mindestens zwei Komponenten.", block_id)
            weights = pd.to_numeric(members.get("weight", pd.Series(dtype=float)), errors="coerce")
            if weights.isna().any() or (weights < 0).any():
                _add(findings, "error", "Z-Blöcke", "Gewichteter Block enthält ungültige Gewichte.", block_id)
            elif not isclose(float(weights.sum()), 1.0, rel_tol=0, abs_tol=1e-6):
                _add(
                    findings,
                    "error",
                    "Z-Blöcke",
                    (
                        "Gewichtssumme beträgt "
                        f"{float(weights.sum()) * 100:.2f}".replace(".", ",")
                        + " % statt 100 %."
                    ),
                    block_id,
                )

        elif block_type == "redundancy":
            if len(members) != 2:
                _add(
                    findings,
                    "error",
                    "Z-Blöcke",
                    "Redundanzblock benötigt in der aktuellen Version genau zwei Komponenten.",
                    block_id,
                )
        else:
            _add(findings, "error", "Z-Blöcke", f"Unbekannter Blocktyp '{block_type}'.", block_id)


def _check_technical_decompositions(
    findings: list[dict],
    components: pd.DataFrame,
    decompositions: pd.DataFrame,
    members: pd.DataFrame,
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Prüft technische Zerlegungen einschließlich Rekursion und Gewichtung."""
    if decompositions.empty and members.empty:
        return

    component_ids = set(components.get("component_id", pd.Series(dtype=str)).astype(str))
    parent_ids = set(decompositions.get("parent_component_id", pd.Series(dtype=str)).astype(str))
    valid_relations = {"direct", "redundancy", "weighted"}

    process_used = set(direct_usages.get("component_id", pd.Series(dtype=str)).astype(str))
    process_used.update(block_members.get("component_id", pd.Series(dtype=str)).astype(str))
    child_ids = set(members.get("child_component_id", pd.Series(dtype=str)).astype(str))
    for component_id in sorted(process_used.intersection(child_ids)):
        _add(
            findings,
            "error",
            "Technische Zerlegung",
            "Technische Unterkomponente wird gleichzeitig auf Prozessebene verwendet.",
            component_id,
        )

    if decompositions.get("parent_component_id", pd.Series(dtype=str)).astype(str).duplicated().any():
        _add(findings, "error", "Technische Zerlegung", "Eine Komponente besitzt mehrere technische Zerlegungen.")

    duplicate_children = members.get("child_component_id", pd.Series(dtype=str)).astype(str)
    if duplicate_children.duplicated().any():
        duplicate_child = duplicate_children.loc[duplicate_children.duplicated(keep=False)].iloc[0]
        _add(
            findings,
            "error",
            "Technische Zerlegung",
            "Unterkomponente ist mehreren technischen Komponenten untergeordnet.",
            str(duplicate_child),
        )

    for _, decomposition in decompositions.iterrows():
        parent_id = str(decomposition.get("parent_component_id", ""))
        relation = str(decomposition.get("relation_type", ""))
        if parent_id not in component_ids:
            _add(findings, "error", "Technische Zerlegung", "Übergeordnete Komponente existiert nicht.", parent_id)
            continue
        if relation not in valid_relations:
            _add(findings, "error", "Technische Zerlegung", f"Unbekannte Verknüpfungsform '{relation}'.", parent_id)
        child_rows = members.loc[members["parent_component_id"].astype(str) == parent_id]
        if len(child_rows) < 2:
            _add(findings, "error", "Technische Zerlegung", "Mindestens zwei Unterkomponenten sind erforderlich.", parent_id)
        if child_rows.get("child_component_id", pd.Series(dtype=str)).astype(str).duplicated().any():
            _add(findings, "error", "Technische Zerlegung", "Eine Unterkomponente ist mehrfach enthalten.", parent_id)
        if relation == "weighted" and not child_rows.empty:
            weights = pd.to_numeric(child_rows.get("weight", pd.Series(dtype=float)), errors="coerce")
            if weights.isna().any() or (weights < 0).any():
                _add(findings, "error", "Technische Zerlegung", "Gewichtete Zerlegung enthält ungültige Gewichte.", parent_id)
            elif not isclose(float(weights.sum()), 1.0, rel_tol=0, abs_tol=1e-6):
                _add(findings, "error", "Technische Zerlegung", "Gewichte müssen zusammen 100 % ergeben.", parent_id)

    for _, member in members.iterrows():
        parent_id = str(member.get("parent_component_id", ""))
        child_id = str(member.get("child_component_id", ""))
        if parent_id not in parent_ids:
            _add(findings, "error", "Technische Zerlegung", "Unterelement besitzt keine zugehörige Zerlegung.", parent_id)
        if child_id not in component_ids:
            _add(findings, "error", "Technische Zerlegung", "Unterkomponente existiert nicht.", f"{parent_id} / {child_id}")
        if parent_id == child_id:
            _add(findings, "error", "Technische Zerlegung", "Eine Komponente kann nicht sich selbst untergeordnet werden.", parent_id)

    try:
        from core.technical import validate_no_cycles
        validate_no_cycles(members)
    except ValueError as exc:
        _add(findings, "error", "Technische Zerlegung", str(exc))


def _check_duplicate_usage(
    findings: list[dict],
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Prüft, ob Komponenten innerhalb eines Prozessschritts mehrfach verwendet werden."""
    direct_pairs = direct_usages[["process_id", "component_id"]].astype(str) if not direct_usages.empty else pd.DataFrame()
    member_pairs = block_members[["process_id", "component_id"]].astype(str) if not block_members.empty else pd.DataFrame()

    if not direct_pairs.empty and direct_pairs.duplicated().any():
        duplicates = direct_pairs.loc[direct_pairs.duplicated(keep=False)].drop_duplicates()
        for _, row in duplicates.iterrows():
            _add(
                findings,
                "error",
                "Modellierung",
                "Komponente ist im selben Prozess mehrfach direkt modelliert.",
                f"{row['process_id']} / {row['component_id']}",
            )

    if not member_pairs.empty and member_pairs.duplicated().any():
        duplicates = member_pairs.loc[
            member_pairs.duplicated(keep=False)
        ].drop_duplicates()
        for _, row in duplicates.iterrows():
            _add(
                findings,
                "error",
                "Modellierung",
                "Komponente ist im selben Prozess mehrfach in Z-Blöcken modelliert.",
                f"{row['process_id']} / {row['component_id']}",
            )

    if not direct_pairs.empty and not member_pairs.empty:
        overlap = direct_pairs.merge(member_pairs, on=["process_id", "component_id"]).drop_duplicates()
        for _, row in overlap.iterrows():
            _add(
                findings,
                "error",
                "Modellierung",
                "Komponente wird im selben Prozess direkt und zusätzlich in einem Z-Block verwendet.",
                f"{row['process_id']} / {row['component_id']}",
            )


def _check_impacts(
    findings: list[dict],
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Prüft die Impact-Werte auf gültige und konsistente Werte."""
    impact_columns = ["impact_a", "impact_c", "impact_i", "impact_au"]

    for _, row in direct_usages.iterrows():
        values = [_float_or_none(row.get(column)) for column in impact_columns]
        if any(value is None or value < 0 for value in values):
            _add(findings, "error", "Impacts", "Mindestens ein Impact ist ungültig.", str(row["usage_id"]))
        elif all(value == 0 for value in values):
            _add(findings, "warning", "Impacts", "Alle vier Impacts sind 0.", str(row["usage_id"]))

    for _, row in block_members.iterrows():
        values = [_float_or_none(row.get(column)) for column in impact_columns]
        entity = f"{row['block_id']} / {row['component_id']}"
        if any(value is None or value < 0 for value in values):
            _add(findings, "error", "Impacts", "Mindestens ein Impact ist ungültig.", entity)
        elif all(value == 0 for value in values):
            _add(findings, "warning", "Impacts", "Alle vier Impacts sind 0.", entity)


def _check_sequences(
    findings: list[dict],
    processes: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
) -> None:
    """Prüft sequences auf gültige und konsistente Werte."""
    for _, process in processes.iterrows():
        process_id = str(process["process_id"])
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
        expected = list(range(1, len(values) + 1))
        if sorted(values) != expected:
            _add(
                findings,
                "warning",
                "RBD-Reihenfolge",
                "Reihenfolge ist nicht lückenlos. Beim nächsten Speichern wird sie normalisiert.",
                process_id,
            )


def _check_unused_components(
    findings: list[dict],
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_members: pd.DataFrame,
) -> None:
    """Prüft unused Komponenten auf gültige und konsistente Werte."""
    used = set(direct_usages.get("component_id", pd.Series(dtype=str)).astype(str))
    used.update(block_members.get("component_id", pd.Series(dtype=str)).astype(str))
    used.update(technical_members.get("child_component_id", pd.Series(dtype=str)).astype(str))

    for _, component in components.iterrows():
        component_id = str(component["component_id"])
        if component_id not in used:
            _add(
                findings,
                "info",
                "Komponenten",
                "Komponente ist aktuell in keinem Prozess verwendet.",
                f"{component_id} · {component['name']}",
            )


def _float_or_none(value) -> float | None:
    """Wandelt einen Wert in eine Fließkommazahl um oder liefert bei leerer Eingabe None."""
    try:
        if pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _add(
    findings: list[dict],
    severity: str,
    category: str,
    message: str,
    entity: str = "",
) -> None:
    """Fügt einen Prüfhinweis zur Ergebnisliste der Modellvalidierung hinzu."""
    findings.append(
        {
            "severity": severity,
            "category": category,
            "entity": entity,
            "message": message,
        }
    )
