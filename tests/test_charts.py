"""Prüft die Datenaufbereitung der verwendeten Diagramme.

Autor: Udo Schmidt
"""

from core.charts import (
    business_risk_horizontal_figure,
    process_risk_heatmap_figure,
)
from core.engine import (
    calculate_business_results,
    calculate_process_results,
)


def test_result_charts_build_from_mini_model(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Diagramme der Ergebnisdarstellung."""
    business = calculate_business_results(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    processes = calculate_process_results(
        mini_model["processes"],
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    business_figure = business_risk_horizontal_figure(business)
    heatmap = process_risk_heatmap_figure(processes, ["P1", "P2"])
    assert len(business_figure.data) == 1
    assert len(business_figure.data[0].x) == 4

    assert len(heatmap.data) == 1
    assert len(heatmap.data[0].z) == 2
    assert all(len(row) == 4 for row in heatmap.data[0].z)

