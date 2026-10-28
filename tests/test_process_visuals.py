"""Prüft die HTML-Darstellung von Prozessketten.

Autor: Udo Schmidt
"""

from core.engine import calculate_process_results
from core.process_visuals import process_risk_chain_html


def test_process_risk_chain_contains_order_and_values(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Prozesskette mit Risikowerten."""
    processes = calculate_process_results(
        mini_model["processes"],
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )

    html = process_risk_chain_html(
        processes,
        "I",
        ["P2", "P1"],
    )

    assert "P2" in html
    assert "P1" in html
    assert html.index("P2") < html.index("P1")
    assert "höchster Risikowert" in html
    assert "process-risk-chain" in html
    assert "Impact" in html
