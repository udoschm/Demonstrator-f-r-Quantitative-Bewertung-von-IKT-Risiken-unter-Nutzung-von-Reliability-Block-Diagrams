"""Prüft die fachliche und strukturelle Modellvalidierung.

Autor: Udo Schmidt
"""

from core.model_validation import validate_model, validation_counts


def test_complete_mini_model_has_no_errors(mini_model):
    """Prüft einen konkreten Anwendungsfall für die fachliche Modellvalidierung."""
    findings = validate_model(
        business_name="Mini-Beispiel",
        **mini_model,
    )
    assert validation_counts(findings)["error"] == 0


def test_invalid_weight_sum_is_detected(mini_model):
    """Prüft einen konkreten Anwendungsfall für die fachliche Modellvalidierung."""
    mini_model["block_members"].loc[
        mini_model["block_members"]["block_id"] == "Z1",
        "weight",
    ] = [0.4, 0.5]

    findings = validate_model(
        business_name="Mini-Beispiel",
        **mini_model,
    )
    assert validation_counts(findings)["error"] >= 1
    assert findings["message"].str.contains("Gewichtssumme").any()
