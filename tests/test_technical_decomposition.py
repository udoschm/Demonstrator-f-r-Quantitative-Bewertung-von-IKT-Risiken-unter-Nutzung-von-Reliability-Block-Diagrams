"""Prüft die rekursive technische Zerlegung von Komponenten."""

from __future__ import annotations

import pandas as pd
import pytest

from core.engine import component_probability
from core.technical import effective_probability, recalculate_component_probabilities, validate_no_cycles


def _components() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"component_id": "K1", "name": "Parent", "failure_rate": 0.01, "repair_rate": 0.99, "probability_a": 0.01, "probability_c": 0.10, "probability_i": 0.10, "probability_au": 0.10, "probability_mode": "direct"},
            {"component_id": "K2", "name": "Child A", "failure_rate": 0.02, "repair_rate": 0.98, "probability_a": 0.02, "probability_c": 0.20, "probability_i": 0.10, "probability_au": 0.05, "probability_mode": "direct"},
            {"component_id": "K3", "name": "Child B", "failure_rate": 0.03, "repair_rate": 0.97, "probability_a": 0.03, "probability_c": 0.30, "probability_i": 0.20, "probability_au": 0.10, "probability_mode": "direct"},
            {"component_id": "K4", "name": "Leaf A", "failure_rate": 0.04, "repair_rate": 0.96, "probability_a": 0.04, "probability_c": 0.05, "probability_i": 0.05, "probability_au": 0.05, "probability_mode": "direct"},
            {"component_id": "K5", "name": "Leaf B", "failure_rate": 0.05, "repair_rate": 0.95, "probability_a": 0.05, "probability_c": 0.10, "probability_i": 0.10, "probability_au": 0.10, "probability_mode": "direct"},
        ]
    )


def test_direct_technical_decomposition_uses_series_probability():
    components = _components()
    decompositions = pd.DataFrame([{"parent_component_id": "K1", "relation_type": "direct"}])
    members = pd.DataFrame(
        [
            {"parent_component_id": "K1", "child_component_id": "K2", "weight": pd.NA, "sort_order": 1},
            {"parent_component_id": "K1", "child_component_id": "K3", "weight": pd.NA, "sort_order": 2},
        ]
    )

    assert effective_probability("K1", "A", components, decompositions, members) == pytest.approx(1 - 0.98 * 0.97)
    assert effective_probability("K1", "C", components, decompositions, members) == pytest.approx(1 - 0.8 * 0.7)


def test_redundancy_technical_decomposition_separates_availability_and_security_goals():
    components = _components()
    decompositions = pd.DataFrame([{"parent_component_id": "K1", "relation_type": "redundancy"}])
    members = pd.DataFrame(
        [
            {"parent_component_id": "K1", "child_component_id": "K2", "weight": pd.NA, "sort_order": 1},
            {"parent_component_id": "K1", "child_component_id": "K3", "weight": pd.NA, "sort_order": 2},
        ]
    )

    assert effective_probability("K1", "A", components, decompositions, members) == pytest.approx(0.02 * 0.03)
    assert effective_probability("K1", "C", components, decompositions, members) == pytest.approx(1 - 0.8 * 0.7)


def test_weighted_technical_decomposition_uses_functional_shares():
    components = _components()
    decompositions = pd.DataFrame([{"parent_component_id": "K1", "relation_type": "weighted"}])
    members = pd.DataFrame(
        [
            {"parent_component_id": "K1", "child_component_id": "K2", "weight": 0.25, "sort_order": 1},
            {"parent_component_id": "K1", "child_component_id": "K3", "weight": 0.75, "sort_order": 2},
        ]
    )

    assert effective_probability("K1", "C", components, decompositions, members) == pytest.approx(0.25 * 0.20 + 0.75 * 0.30)


def test_technical_decomposition_is_recursive_and_updates_component_mode():
    components = _components()
    decompositions = pd.DataFrame(
        [
            {"parent_component_id": "K1", "relation_type": "direct"},
            {"parent_component_id": "K2", "relation_type": "redundancy"},
        ]
    )
    members = pd.DataFrame(
        [
            {"parent_component_id": "K1", "child_component_id": "K2", "weight": pd.NA, "sort_order": 1},
            {"parent_component_id": "K1", "child_component_id": "K3", "weight": pd.NA, "sort_order": 2},
            {"parent_component_id": "K2", "child_component_id": "K4", "weight": pd.NA, "sort_order": 1},
            {"parent_component_id": "K2", "child_component_id": "K5", "weight": pd.NA, "sort_order": 2},
        ]
    )

    recalculated = recalculate_component_probabilities(components, decompositions, members)
    k2 = recalculated.loc[recalculated["component_id"] == "K2"].iloc[0]
    k1 = recalculated.loc[recalculated["component_id"] == "K1"].iloc[0]

    assert k2["probability_mode"] == "derived"
    assert component_probability(k2, "A") == pytest.approx(0.04 * 0.05)
    assert component_probability(k1, "A") == pytest.approx(1 - (1 - 0.04 * 0.05) * (1 - 0.03))


def test_cycle_validation_rejects_recursive_loop():
    members = pd.DataFrame(
        [
            {"parent_component_id": "K1", "child_component_id": "K2", "weight": pd.NA, "sort_order": 1},
            {"parent_component_id": "K2", "child_component_id": "K1", "weight": pd.NA, "sort_order": 1},
        ]
    )

    with pytest.raises(ValueError, match="Zyklus"):
        validate_no_cycles(members)


def test_direct_security_inputs_are_restored_after_decomposition_is_removed():
    components = _components()
    decompositions = pd.DataFrame([{"parent_component_id": "K1", "relation_type": "direct"}])
    members = pd.DataFrame(
        [
            {"parent_component_id": "K1", "child_component_id": "K2", "weight": pd.NA, "sort_order": 1},
            {"parent_component_id": "K1", "child_component_id": "K3", "weight": pd.NA, "sort_order": 2},
        ]
    )

    derived = recalculate_component_probabilities(components, decompositions, members)
    assert float(derived.loc[derived["component_id"] == "K1", "probability_c"].iloc[0]) == pytest.approx(0.44)

    restored = recalculate_component_probabilities(
        derived,
        pd.DataFrame(columns=["parent_component_id", "relation_type"]),
        pd.DataFrame(columns=["parent_component_id", "child_component_id", "weight", "sort_order"]),
    )
    k1 = restored.loc[restored["component_id"] == "K1"].iloc[0]
    assert k1["probability_mode"] == "direct"
    assert float(k1["probability_c"]) == pytest.approx(0.10)
