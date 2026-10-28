"""Prüft zentrale Berechnungsfunktionen des Rechenkerns.

Autor: Udo Schmidt
"""

from core.engine import (
    calculate_business_contributions,
    calculate_business_results,
)


def test_business_values_match_documented_mini_example(mini_model):
    """Prüft einen konkreten Anwendungsfall für die zentralen Berechnungen der Engine."""
    result = calculate_business_results(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    expected_risks = {"A": 1110.00, "C": 1629.25, "I": 1651.80, "Au": 786.84}

    for _, row in result.iterrows():
        assert row["risk"] == expected_risks[row["goal"]]


def test_business_contributions_sum_to_business_risk(mini_model):
    """Prüft einen konkreten Anwendungsfall für die zentralen Berechnungen der Engine."""
    business = calculate_business_results(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    contributions = calculate_business_contributions(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )

    for goal in ["A", "C", "I", "Au"]:
        expected = business.loc[business["goal"] == goal, "risk"].iloc[0]
        actual = contributions.loc[contributions["goal"] == goal, "risk"].sum()
        assert actual == expected
