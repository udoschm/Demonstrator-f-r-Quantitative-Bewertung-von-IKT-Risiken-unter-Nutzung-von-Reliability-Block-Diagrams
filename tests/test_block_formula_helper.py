"""Prüft Hilfsfunktionen für Blockformeln.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_block_formula_helper_is_defined():
    """Prüft einen konkreten Anwendungsfall für die Formellogik von Zwischenblöcken."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "def _block_formula_latex(" in source
    assert "_block_formula_latex(block_type, goal)" in source


def test_block_formula_helper_contains_all_block_cases():
    """Prüft einen konkreten Anwendungsfall für die Formellogik von Zwischenblöcken."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    start = source.index("def _block_formula_latex(")
    end = source.index("def _compact_block_latex(", start)
    helper = source[start:end]

    assert 'block_type == "weighted"' in helper
    assert 'goal == "A"' in helper
    assert "sum_" in helper
    assert "prod_" in helper or "prod" in helper
    assert "max" in helper
    assert "frac" in helper


def test_z_block_display_formulas_keep_process_index():
    results = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    pdf = (ROOT / "core" / "calculations_pdf.py").read_text(encoding="utf-8")

    assert 'R_{{Z,p,{goal_tex}}}' in results
    assert 'I_{{Z,p,{goal_tex}}}' in results
    assert 'I_{{1,p,{goal_tex}}}' in results
    assert 'I_{{2,p,{goal_tex}}}' in results
    assert 'I_{{Z,p,{goal_tex}}}' in pdf
