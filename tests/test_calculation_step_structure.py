"""Prüft Aufbau und Reihenfolge der dargestellten Rechenschritte.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_four_step_structure_helper_exists():
    """Prüft einen konkreten Anwendungsfall für die vierstufige Darstellung einzelner Berechnungen."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "def _render_four_step_result(" in source
    assert '_calc_step("Formel", 1)' in source
    assert '_calc_step("Werte", 2)' in source
    assert '_calc_step("Berechnung", 3)' in source
    assert '_calc_step("Ergebnis", 4)' in source


def test_direct_process_and_business_keep_four_step_math():
    """Prüft einen konkreten Anwendungsfall für die vierstufige Darstellung einzelner Berechnungen."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    direct_start = source.index("def _render_direct_usage_compact(")
    direct_end = source.index("def _render_block_compact(", direct_start)
    assert "_render_four_step_result(" in source[direct_start:direct_end]

    process_start = source.index("def _render_process_aggregation_compact(")
    process_end = source.index("def _render_bottom_up_business_compact(", process_start)
    assert "_render_four_step_result(" in source[process_start:process_end]

    business_start = source.index("def _render_bottom_up_business_compact(")
    business_end = source.index("def _render_direct_business_contexts_compact(", business_start)
    assert "_render_four_step_result(" in source[business_start:business_end]


def test_component_availability_example_has_all_four_steps():
    """Prüft einen konkreten Anwendungsfall für die vierstufige Darstellung einzelner Berechnungen."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    start = source.index("def _render_bottom_up_component_inputs_compact(")
    end = source.index("def _component_context_labels(", start)
    block = source[start:end]

    assert '_calc_step("Formel", 1)' in block
    assert '_calc_step("Werte", 2)' in block
    assert '_calc_step("Berechnung", 3)' in block
    assert '_calc_step("Ergebnis", 4)' in block


def test_reduced_step_styles_exist():
    """Prüft einen konkreten Anwendungsfall für die vierstufige Darstellung einzelner Berechnungen."""
    styles = (ROOT / "core" / "styles.py").read_text(encoding="utf-8")

    assert ".calc-step-label {" in styles
    assert ".calc-step-label.is-result" in styles
