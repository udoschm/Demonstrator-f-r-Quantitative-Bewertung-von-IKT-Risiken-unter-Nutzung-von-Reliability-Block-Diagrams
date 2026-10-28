"""Prüft Korrekturen zur Konsistenz der Berechnungen und Daten.

Autor: Udo Schmidt
"""

import sys
import types

import pandas as pd
import pytest

if "streamlit" not in sys.modules:
    streamlit_stub = types.ModuleType("streamlit")
    streamlit_stub.session_state = {}
    sys.modules["streamlit"] = streamlit_stub

from core.engine import (
    calculate_direct_usage,
    calculate_process_results,
    component_probability,
)
from core.model_validation import validate_model
from core.project_io import normalize_and_validate_project


def _component(*, stored_a=0.9):
    """Erstellt eine Komponente mit Testwerten."""
    return {
        "component_id": "K1",
        "name": "Test",
        "failure_rate": 0.0005,
        "repair_rate": 0.5,
        "probability_a": stored_a,
        "probability_c": 0.01,
        "probability_i": 0.02,
        "probability_au": 0.03,
    }


def _project(block_member_rows):
    """Erstellt ein Testprojekt für die nachfolgenden Prüfungen."""
    return {
        "format_version": 1,
        "business_name": "Test",
        "tables": {
            "components": [_component(stored_a=0.8), {
                **_component(stored_a=0.7),
                "component_id": "K2",
                "name": "Zwei",
            }],
            "processes": [
                {"process_id": "P1", "name": "P1", "description": "", "sort_order": 1}
            ],
            "direct_usages": [],
            "blocks": [
                {"block_id": "Z1", "process_id": "P1", "name": "Z1", "block_type": "weighted", "sequence_order": 1},
                {"block_id": "Z2", "process_id": "P1", "name": "Z2", "block_type": "weighted", "sequence_order": 2},
            ],
            "block_members": block_member_rows,
        },
    }


def test_availability_probability_is_always_derived_from_lambda_mu():
    """Prüft einen konkreten Anwendungsfall für die Konsistenz zwischen Import, Engine und Modellvalidierung."""
    component = pd.Series(_component(stored_a=0.75))
    expected = 0.0005 / (0.0005 + 0.5)

    assert component_probability(component, "A") == pytest.approx(expected)
    assert component_probability(component, "A") != pytest.approx(0.75)


def test_direct_usage_ignores_stale_probability_a():
    """Prüft einen konkreten Anwendungsfall für die Konsistenz zwischen Import, Engine und Modellvalidierung."""
    components = pd.DataFrame([_component(stored_a=0.75)])
    usage = pd.Series({
        "usage_id": "U1",
        "process_id": "P1",
        "component_id": "K1",
        "impact_a": 1000.0,
        "impact_c": 1000.0,
        "impact_i": 1000.0,
        "impact_au": 1000.0,
        "sequence_order": 1,
    })
    result = calculate_direct_usage(usage, components)
    expected = 0.0005 / (0.0005 + 0.5)

    assert result["A"]["probability"] == pytest.approx(expected)
    assert result["A"]["risk"] == pytest.approx(1000 * expected)


def test_import_synchronizes_stored_probability_a():
    """Prüft einen konkreten Anwendungsfall für die Konsistenz zwischen Import, Engine und Modellvalidierung."""
    project = _project([
        {"block_id": "Z1", "process_id": "P1", "component_id": "K1", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
        {"block_id": "Z1", "process_id": "P1", "component_id": "K2", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
    ])
    # Remove unused Z2 to keep the project valid.
    project["tables"]["blocks"] = project["tables"]["blocks"][:1]
    normalized = normalize_and_validate_project(project)
    row = normalized["tables"]["components"].iloc[0]

    assert float(row["probability_a"]) == pytest.approx(
        float(row["failure_rate"]) / (float(row["failure_rate"]) + float(row["repair_rate"]))
    )


def test_import_rejects_same_component_twice_in_same_block():
    """Prüft einen konkreten Anwendungsfall für die Konsistenz zwischen Import, Engine und Modellvalidierung."""
    project = _project([
        {"block_id": "Z1", "process_id": "P1", "component_id": "K1", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
        {"block_id": "Z1", "process_id": "P1", "component_id": "K1", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
    ])
    project["tables"]["blocks"] = project["tables"]["blocks"][:1]

    with pytest.raises(ValueError, match="K1.*P1.*mehrfach"):
        normalize_and_validate_project(project)


def test_import_rejects_same_component_across_two_blocks_of_one_process():
    """Prüft einen konkreten Anwendungsfall für die Konsistenz zwischen Import, Engine und Modellvalidierung."""
    project = _project([
        {"block_id": "Z1", "process_id": "P1", "component_id": "K1", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
        {"block_id": "Z1", "process_id": "P1", "component_id": "K2", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
        {"block_id": "Z2", "process_id": "P1", "component_id": "K1", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
        {"block_id": "Z2", "process_id": "P1", "component_id": "K2", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
    ])

    with pytest.raises(ValueError, match="K1.*P1.*mehrfach"):
        normalize_and_validate_project(project)


def test_runtime_engine_rejects_duplicate_component_usage_in_process():
    """Prüft einen konkreten Anwendungsfall für die Konsistenz zwischen Import, Engine und Modellvalidierung."""
    components = pd.DataFrame([_component(stored_a=0.75)])
    processes = pd.DataFrame([
        {"process_id": "P1", "name": "P1", "description": "", "sort_order": 1}
    ])
    direct = pd.DataFrame([
        {"usage_id": "U1", "process_id": "P1", "component_id": "K1", "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1, "sequence_order": 1}
    ])
    blocks = pd.DataFrame([
        {"block_id": "Z1", "process_id": "P1", "name": "Z1", "block_type": "weighted", "sequence_order": 2}
    ])
    members = pd.DataFrame([
        {"block_id": "Z1", "process_id": "P1", "component_id": "K1", "weight": 1.0, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1}
    ])

    with pytest.raises(ValueError, match="K1.*P1.*mehrfach"):
        calculate_process_results(processes, components, direct, blocks, members)


def test_model_validation_flags_duplicate_block_member_component():
    """Prüft einen konkreten Anwendungsfall für die Konsistenz zwischen Import, Engine und Modellvalidierung."""
    components = pd.DataFrame([_component(), {**_component(), "component_id": "K2", "name": "Zwei"}])
    processes = pd.DataFrame([{"process_id": "P1", "name": "P1", "description": "", "sort_order": 1}])
    direct = pd.DataFrame(columns=["usage_id", "process_id", "component_id", "impact_a", "impact_c", "impact_i", "impact_au", "sequence_order"])
    blocks = pd.DataFrame([{"block_id": "Z1", "process_id": "P1", "name": "Z1", "block_type": "weighted", "sequence_order": 1}])
    members = pd.DataFrame([
        {"block_id": "Z1", "process_id": "P1", "component_id": "K1", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
        {"block_id": "Z1", "process_id": "P1", "component_id": "K1", "weight": 0.5, "impact_a": 1, "impact_c": 1, "impact_i": 1, "impact_au": 1},
    ])
    findings = validate_model(
        business_name="Test", components=components, processes=processes,
        direct_usages=direct, blocks=blocks, block_members=members,
    )

    messages = " ".join(findings["message"].astype(str))
    assert "mehrfach in Z-Blöcken" in messages
