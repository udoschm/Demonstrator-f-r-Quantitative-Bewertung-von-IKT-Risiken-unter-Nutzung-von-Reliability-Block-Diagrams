"""Prüft Speicherung und Normalisierung technischer Zerlegungen."""

from __future__ import annotations

import pytest

from core.engine import calculate_process_results
from core.project_io import PROJECT_FORMAT_VERSION, normalize_and_validate_project


def _component(component_id: str, c: float) -> dict:
    return {
        "component_id": component_id,
        "name": component_id,
        "failure_rate": c,
        "repair_rate": 1.0 - c,
        "probability_a": c,
        "probability_c": c,
        "probability_i": c,
        "probability_au": c,
    }


def test_project_io_recalculates_derived_component_and_process_uses_it():
    project = {
        "format_version": PROJECT_FORMAT_VERSION,
        "business_name": "Test",
        "tables": {
            "components": [_component("K1", 0.10), _component("K2", 0.02), _component("K3", 0.03)],
            "processes": [{"process_id": "P1", "name": "Prozess", "description": "", "sort_order": 1}],
            "direct_usages": [{
                "usage_id": "U1", "process_id": "P1", "component_id": "K1", "sequence_order": 1,
                "impact_a": 1000.0, "impact_c": 1000.0, "impact_i": 1000.0, "impact_au": 1000.0,
            }],
            "blocks": [],
            "block_members": [],
            "technical_decompositions": [{"parent_component_id": "K1", "relation_type": "direct"}],
            "technical_members": [
                {"parent_component_id": "K1", "child_component_id": "K2", "weight": None, "sort_order": 1},
                {"parent_component_id": "K1", "child_component_id": "K3", "weight": None, "sort_order": 2},
            ],
        },
    }

    normalized = normalize_and_validate_project(project)
    components = normalized["tables"]["components"]
    k1 = components.loc[components["component_id"] == "K1"].iloc[0]
    expected = 1.0 - (1.0 - 0.02) * (1.0 - 0.03)

    assert k1["probability_mode"] == "derived"
    assert float(k1["probability_a"]) == pytest.approx(expected)
    assert float(k1["probability_c"]) == pytest.approx(expected)

    results = calculate_process_results(
        normalized["tables"]["processes"],
        components,
        normalized["tables"]["direct_usages"],
        normalized["tables"]["blocks"],
        normalized["tables"]["block_members"],
    )
    av = results.loc[results["goal"] == "A"].iloc[0]
    assert float(av["probability"]) == pytest.approx(expected)
    assert float(av["risk"]) == pytest.approx(1000.0 * expected)
