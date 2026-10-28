"""Prüft die kompakte Darstellung der Berechnungsansicht.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_reduced_layout_helpers_exist():
    """Prüft einen konkreten Anwendungsfall für das reduzierte Layout der Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "def _calc_section_title(" in source
    assert "def _calc_entity_title(" in source
    assert "def _calc_goal_title(" in source
    assert "def _render_goal_grid(" in source


def test_technical_and_process_sections_are_reduced_and_separate():
    """Prüft einen konkreten Anwendungsfall für das reduzierte Layout der Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert '"## 03 · Technische Bausteine"' in source
    assert '"## 04 · Prozesswerte"' in source
    assert '"Eingehende technische Ergebnisse"' in source
    assert '"Prozessaggregation"' in source


def test_direct_and_block_use_no_bordered_container():
    """Prüft einen konkreten Anwendungsfall für das reduzierte Layout der Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    direct_start = source.index("def _render_direct_usage_compact(")
    direct_end = source.index("def _render_block_compact(", direct_start)
    assert "st.container(border=True)" not in source[direct_start:direct_end]

    block_start = source.index("def _render_block_compact(")
    block_end = source.index("def _block_formula_latex(", block_start)
    assert "st.container(border=True)" not in source[block_start:block_end]


def test_goal_calculations_use_two_column_grid():
    """Prüft einen konkreten Anwendungsfall für das reduzierte Layout der Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "left, right = st.columns(2, gap=\"large\")" in source
    assert source.count("_render_goal_grid(render_goal)") >= 3


def test_formula_values_calculation_result_remain():
    """Prüft einen konkreten Anwendungsfall für das reduzierte Layout der Berechnungsseite."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert '_calc_step("Formel", 1)' in source
    assert '_calc_step("Werte", 2)' in source
    assert '_calc_step("Berechnung", 3)' in source
    assert '_calc_step("Ergebnis", 4)' in source
    assert "st.latex(" in source


def test_reduced_styles_exist():
    """Prüft einen konkreten Anwendungsfall für das reduzierte Layout der Berechnungsseite."""
    styles = (ROOT / "core" / "styles.py").read_text(encoding="utf-8")

    assert ".calc-simple-section {" in styles
    assert ".calc-simple-entity {" in styles
    assert ".calc-simple-goal {" in styles
    assert ".calc-step-label {" in styles
    assert ".calc-light-divider {" in styles
