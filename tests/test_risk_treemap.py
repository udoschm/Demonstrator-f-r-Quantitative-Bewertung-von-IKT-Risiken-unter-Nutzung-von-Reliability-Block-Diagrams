"""Prüft Aufbau und Daten der Risiko-Treemap.

Autor: Udo Schmidt
"""

import pandas as pd
import pytest

from core.charts import process_risk_treemap_figure
from core.engine import (
    calculate_business_results,
    calculate_process_contributions,
    calculate_process_results,
)


def _all_contributions(model, process_results):
    """Erstellt vollständige Risikobeiträge für die Treemap-Tests."""
    frames = []
    names = dict(
        zip(
            process_results["process_id"].astype(str),
            process_results["process_name"].astype(str),
        )
    )
    for process_id in (
        process_results["process_id"]
        .astype(str)
        .drop_duplicates()
    ):
        frame = calculate_process_contributions(
            process_id,
            model["components"],
            model["direct_usages"],
            model["blocks"],
            model["block_members"],
        )
        frame = frame.copy()
        frame["process_name"] = names[process_id]
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def _inputs(model):
    """Erstellt die Eingabedaten für den nachfolgenden Test."""
    business = calculate_business_results(
        model["components"],
        model["direct_usages"],
        model["blocks"],
        model["block_members"],
    )
    processes = calculate_process_results(
        model["processes"],
        model["components"],
        model["direct_usages"],
        model["blocks"],
        model["block_members"],
    )
    contributions = _all_contributions(model, processes)
    return business, processes, contributions


def test_treemap_builds_goal_process_element_hierarchy(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Datenstruktur der Risiko-Treemap."""
    business, processes, contributions = _inputs(mini_model)

    figure = process_risk_treemap_figure(
        business,
        processes,
        contributions,
        ["P1", "P2"],
    )

    assert len(figure.data) == 1
    trace = figure.data[0]
    assert trace.type == "treemap"

    ids = list(trace.ids)
    assert "root" in ids
    assert "goal:A" in ids
    assert "goal:I" in ids
    assert "goal:I:process:P1" in ids
    assert any(
        node_id.startswith("goal:I:process:P1:")
        for node_id in ids
    )


def test_treemap_root_matches_total_business_risk(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Datenstruktur der Risiko-Treemap."""
    business, processes, contributions = _inputs(mini_model)

    figure = process_risk_treemap_figure(
        business,
        processes,
        contributions,
    )

    trace = figure.data[0]
    root_index = list(trace.ids).index("root")
    root_value = float(trace.values[root_index])
    assert str(trace.labels[root_index]) == "Gesamtrisikowert"

    assert root_value == pytest.approx(
        float(business["risk"].astype(float).sum())
    )


def test_treemap_hover_uses_german_formatted_values(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Datenstruktur der Risiko-Treemap."""
    business, processes, contributions = _inputs(mini_model)

    figure = process_risk_treemap_figure(
        business,
        processes,
        contributions,
    )

    trace = figure.data[0]
    values = [
        str(value)
        for row in trace.customdata
        for value in row
    ]

    assert any("€" in value for value in values)
    assert any("%" in value and "," in value for value in values)
    assert trace.branchvalues == "total"
