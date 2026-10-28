"""Erzeugt die Plotly-Diagramme für die Ergebnisdarstellung im Dashboard.

Autor: Udo Schmidt
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


GOAL_LABELS = {
    "A": "Av – Availability",
    "C": "Conf – Confidentiality",
    "I": "Int – Integrity",
    "Au": "Au – Authenticity",
}

GOAL_ORDER = ["A", "C", "I", "Au"]


def _goal_ordered(frame: pd.DataFrame) -> pd.DataFrame:
    """Sortiert Schutzzielwerte in der festgelegten Reihenfolge Av, Conf, Int und Au."""
    ordered = frame.copy()
    ordered["_goal_order"] = ordered["goal"].map(
        {goal: index for index, goal in enumerate(GOAL_ORDER)}
    )
    return ordered.sort_values("_goal_order").drop(columns="_goal_order")


def _format_currency(value: float) -> str:
    """Formatiert einen Geldbetrag für die Ausgabe."""
    if pd.isna(value):
        return "nicht ableitbar"
    return (
        f"{value:,.2f} €"
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


def _format_probability(value: float) -> str:
    """Formatiert eine Wahrscheinlichkeit für die Ausgabe."""
    return f"{value * 100:.4f} %".replace(".", ",")


def business_risk_horizontal_figure(business: pd.DataFrame) -> go.Figure:
    """Horizontale Business-Risiken je Schutzziel für das Dashboard."""
    ordered = _goal_ordered(business).copy()
    ordered["label"] = ordered["goal"].map(GOAL_LABELS)

    figure = go.Figure(
        go.Bar(
            x=ordered["risk"].astype(float).tolist(),
            y=ordered["label"].tolist(),
            orientation="h",
            text=[
                _format_currency(value)
                for value in ordered["risk"].astype(float)
            ],
            textposition="outside",
            cliponaxis=False,
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Risikowert: %{x:,.2f} €"
                "<extra></extra>"
            ),
        )
    )
    figure.update_layout(
        height=285,
        margin=dict(l=10, r=65, t=10, b=20),
        showlegend=False,
        xaxis_title=None,
        yaxis_title=None,
        separators=",.",
    )
    figure.update_xaxes(rangemode="tozero", tickformat=",.0f")
    return figure


def process_risk_treemap_figure(
    business: pd.DataFrame,
    processes: pd.DataFrame,
    process_contributions: pd.DataFrame,
    process_order: list[str] | None = None,
) -> go.Figure:
    """Hierarchische Risikowert-Treemap: Schutzziel -> Prozess -> Baustein."""
    if process_contributions.empty:
        figure = go.Figure()
        figure.add_annotation(
            text="Keine Risikobeiträge vorhanden.",
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
            showarrow=False,
        )
        figure.update_layout(
            height=520,
            margin=dict(l=10, r=10, t=10, b=10),
        )
        return figure

    process_ids = _process_ids(processes, process_order)
    process_names = _process_name_map(processes)

    ids: list[str] = []
    labels: list[str] = []
    parents: list[str] = []
    values: list[float] = []
    customdata: list[list[str]] = []

    goal_nodes: list[dict[str, object]] = []

    for goal in GOAL_ORDER:
        process_nodes: list[dict[str, object]] = []

        for process_id in process_ids:
            rows = process_contributions.loc[
                (
                    process_contributions["process_id"].astype(str)
                    == str(process_id)
                )
                & (process_contributions["goal"].astype(str) == goal)
            ].copy()

            if rows.empty:
                continue

            leaf_nodes: list[dict[str, object]] = []
            for contribution in rows.itertuples():
                risk = max(float(contribution.risk), 0.0)
                if risk <= 0:
                    continue

                element_id = str(contribution.element_id)
                element_name = str(contribution.element_name)
                element_type = str(contribution.element_type)

                leaf_nodes.append(
                    {
                        "id": (
                            f"goal:{goal}:process:{process_id}:"
                            f"{element_type}:{element_id}"
                        ),
                        "label": f"{element_id} · {element_name}",
                        "value": risk,
                        "type": element_type,
                        "context": (
                            f"{process_id} · "
                            f"{process_names.get(str(process_id), '')}"
                        ),
                        "probability": _format_probability(
                            float(contribution.probability)
                        ),
                        "impact": _format_currency(
                            float(contribution.impact)
                        ),
                        "risk": _format_currency(risk),
                    }
                )

            process_value = sum(
                float(node["value"])
                for node in leaf_nodes
            )
            if process_value <= 0:
                continue

            result_row = processes.loc[
                (
                    processes["process_id"].astype(str)
                    == str(process_id)
                )
                & (processes["goal"].astype(str) == goal)
            ]

            if result_row.empty:
                process_probability = "–"
                process_impact = "–"
                process_risk = _format_currency(process_value)
            else:
                result = result_row.iloc[0]
                process_probability = _format_probability(
                    float(result["probability"])
                )
                process_impact = _format_currency(
                    float(result["impact"])
                )
                process_risk = _format_currency(
                    float(result["risk"])
                )

            process_nodes.append(
                {
                    "id": f"goal:{goal}:process:{process_id}",
                    "label": (
                        f"{process_id} · "
                        f"{process_names.get(str(process_id), '')}"
                    ),
                    "value": process_value,
                    "type": "Prozess",
                    "context": GOAL_LABELS[goal],
                    "probability": process_probability,
                    "impact": process_impact,
                    "risk": process_risk,
                    "children": leaf_nodes,
                }
            )

        goal_value = sum(
            float(node["value"])
            for node in process_nodes
        )
        if goal_value <= 0:
            continue

        business_row = business.loc[
            business["goal"].astype(str) == goal
        ]
        if business_row.empty:
            goal_probability = "–"
            goal_impact = "–"
            goal_risk = _format_currency(goal_value)
        else:
            result = business_row.iloc[0]
            goal_probability = _format_probability(
                float(result["probability"])
            )
            goal_impact = _format_currency(
                float(result["impact"])
            )
            goal_risk = _format_currency(
                float(result["risk"])
            )

        goal_nodes.append(
            {
                "id": f"goal:{goal}",
                "label": GOAL_LABELS[goal],
                "value": goal_value,
                "type": "Schutzziel",
                "context": "Business",
                "probability": goal_probability,
                "impact": goal_impact,
                "risk": goal_risk,
                "children": process_nodes,
            }
        )

    root_value = sum(
        float(node["value"])
        for node in goal_nodes
    )
    if root_value <= 0:
        figure = go.Figure()
        figure.add_annotation(
            text="Keine positiven Risikobeiträge vorhanden.",
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
            showarrow=False,
        )
        figure.update_layout(
            height=520,
            margin=dict(l=10, r=10, t=10, b=10),
        )
        return figure

    ids.append("root")
    labels.append("Gesamtrisikowert")
    parents.append("")
    values.append(root_value)
    customdata.append(
        [
            "Darstellung",
            "Summe der vier jährlichen Schutzzielrisiken",
            "–",
            "–",
            _format_currency(root_value),
        ]
    )

    for goal_node in goal_nodes:
        goal_id = str(goal_node["id"])
        ids.append(goal_id)
        labels.append(str(goal_node["label"]))
        parents.append("root")
        values.append(float(goal_node["value"]))
        customdata.append(
            [
                str(goal_node["type"]),
                str(goal_node["context"]),
                str(goal_node["probability"]),
                str(goal_node["impact"]),
                str(goal_node["risk"]),
            ]
        )

        for process_node in goal_node["children"]:
            process_node_id = str(process_node["id"])
            ids.append(process_node_id)
            labels.append(str(process_node["label"]))
            parents.append(goal_id)
            values.append(float(process_node["value"]))
            customdata.append(
                [
                    str(process_node["type"]),
                    str(process_node["context"]),
                    str(process_node["probability"]),
                    str(process_node["impact"]),
                    str(process_node["risk"]),
                ]
            )

            for leaf_node in process_node["children"]:
                ids.append(str(leaf_node["id"]))
                labels.append(str(leaf_node["label"]))
                parents.append(process_node_id)
                values.append(float(leaf_node["value"]))
                customdata.append(
                    [
                        str(leaf_node["type"]),
                        str(leaf_node["context"]),
                        str(leaf_node["probability"]),
                        str(leaf_node["impact"]),
                        str(leaf_node["risk"]),
                    ]
                )

    figure = go.Figure(
        go.Treemap(
            ids=ids,
            labels=labels,
            parents=parents,
            values=values,
            branchvalues="total",
            customdata=customdata,
            texttemplate=(
                "<b>%{label}</b><br>"
                "%{customdata[4]}"
            ),
            hovertemplate=(
                "<b>%{label}</b><br>"
                "%{customdata[0]}<br>"
                "%{customdata[1]}<br>"
                "Probability: %{customdata[2]}<br>"
                "Impact: %{customdata[3]}<br>"
                "Risikowert: %{customdata[4]}"
                "<extra></extra>"
            ),
            pathbar=dict(visible=True),
            tiling=dict(packing="squarify", pad=3),
        )
    )
    figure.update_layout(
        height=720,
        margin=dict(l=5, r=5, t=5, b=5),
        separators=",.",
        hoverlabel=dict(namelength=-1),
    )
    return figure


def process_risk_heatmap_figure(
    processes: pd.DataFrame,
    process_order: list[str] | None = None,
) -> go.Figure:
    """Heatmap der Prozessrisiken über alle vier Schutzziele."""
    ordered_ids = _process_ids(processes, process_order)
    names = _process_name_map(processes)

    z_values: list[list[float]] = []
    text_values: list[list[str]] = []
    customdata: list[list[list[object]]] = []

    for process_id in ordered_ids:
        row_values: list[float] = []
        row_text: list[str] = []
        row_customdata: list[list[object]] = []

        for goal in GOAL_ORDER:
            row = _process_goal_row(processes, process_id, goal)
            risk = float(row["risk"])
            probability = float(row["probability"])
            impact = float(row["impact"])

            row_values.append(risk)
            row_text.append(_format_currency_compact(risk))
            row_customdata.append(
                [
                    names[process_id],
                    GOAL_LABELS[goal],
                    probability,
                    impact,
                ]
            )

        z_values.append(row_values)
        text_values.append(row_text)
        customdata.append(row_customdata)

    y_labels = [
        f"{process_id} · {names[process_id]}"
        for process_id in ordered_ids
    ]

    figure = go.Figure(
        go.Heatmap(
            z=z_values,
            x=[GOAL_LABELS[goal] for goal in GOAL_ORDER],
            y=y_labels,
            text=text_values,
            texttemplate="%{text}",
            customdata=customdata,
            colorscale="Blues",
            colorbar=dict(title="Risikowert [€]"),
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Schutzziel: %{customdata[1]}<br>"
                "Risikowert: %{z:,.2f} €<br>"
                "Probability: %{customdata[2]:.4%}<br>"
                "Impact: %{customdata[3]:,.2f} €"
                "<extra></extra>"
            ),
        )
    )

    figure.update_layout(
        height=max(360, 145 + len(ordered_ids) * 48),
        margin=dict(l=10, r=10, t=15, b=20),
        xaxis_title=None,
        yaxis_title=None,
        separators=",.",
        hoverlabel=dict(namelength=-1),
    )
    return figure


def _process_ids(
    processes: pd.DataFrame,
    process_order: list[str] | None = None,
) -> list[str]:
    """Liefert die Prozess-IDs in der fachlichen Reihenfolge."""
    available = (
        processes["process_id"]
        .astype(str)
        .drop_duplicates()
        .tolist()
    )
    if not process_order:
        return available

    requested = [str(process_id) for process_id in process_order]
    ordered = [process_id for process_id in requested if process_id in available]
    ordered.extend(
        process_id
        for process_id in available
        if process_id not in ordered
    )
    return ordered


def _process_name_map(processes: pd.DataFrame) -> dict[str, str]:
    """Erstellt eine Zuordnung von Prozess-IDs zu Prozessnamen."""
    rows = (
        processes[["process_id", "process_name"]]
        .drop_duplicates()
        .copy()
    )
    return dict(
        zip(
            rows["process_id"].astype(str),
            rows["process_name"].astype(str),
        )
    )


def _process_goal_row(
    processes: pd.DataFrame,
    process_id: str,
    goal: str,
) -> pd.Series:
    """Bereitet die Risikowerte eines Prozesses für ein Schutzziel auf."""
    rows = processes.loc[
        (processes["process_id"].astype(str) == str(process_id))
        & (processes["goal"].astype(str) == str(goal))
    ]
    if rows.empty:
        raise ValueError(
            f"Kein Prozesswert für {process_id} / {goal} vorhanden."
        )
    return rows.iloc[0]


def _format_currency_compact(value: float) -> str:
    """Formatiert einen Geldbetrag platzsparend für Diagramme."""
    absolute = abs(float(value))
    if absolute >= 1_000_000:
        return f"{value / 1_000_000:.1f} Mio. €".replace(".", ",")
    if absolute >= 1_000:
        return f"{value / 1_000:.1f} Tsd. €".replace(".", ",")
    return _format_currency(value)
