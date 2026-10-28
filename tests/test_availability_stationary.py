"""Prüft die aktuelle Availability-Logik mit stationärer Nichtverfügbarkeit."""

from pathlib import Path

import pytest

from core.calculations import probability_of_unavailability, risk


ROOT = Path(__file__).resolve().parents[1]


def test_stationary_unavailability_uses_lambda_and_mu():
    probability = probability_of_unavailability(0.001, 0.1)
    assert probability == pytest.approx(0.001 / 0.101)


def test_availability_risk_uses_generic_impact_probability_rule():
    probability = probability_of_unavailability(0.001, 0.1)
    impact = 25_000.0
    assert risk(impact, probability) == pytest.approx(impact * probability)


def test_modeling_ui_uses_process_related_availability_impact():
    source = (ROOT / "views" / "modeling.py").read_text(encoding="utf-8")
    assert '"Impact Av – Availability"' in source
    assert "Ausfallkostenrate" not in source
    assert "annualized_availability_impact" not in source


def test_results_ui_does_not_annualize_stationary_unavailability():
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    assert r"H_{1a}=8760\,\mathrm{h}" not in source
    assert "expected_downtime_hours" not in source
    assert "annualized_availability_impact" not in source
