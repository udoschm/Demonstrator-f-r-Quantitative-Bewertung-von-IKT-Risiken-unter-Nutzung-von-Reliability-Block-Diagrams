"""Prüft den numerischen Rechenweg der schutzzielübergreifenden Aggregation."""

from unittest.mock import MagicMock

import pandas as pd

from core.calculations_pdf import (
    _math_formula_drawing,
    _total_risk_calculation_math_lines,
)
from core.dashboard import total_risk
from views import results as results_view


def _four_goal_results():
    # Nicht in Schutzzielreihenfolge: Ausgabe muss dennoch Av, Conf, Int, Au folgen.
    return pd.DataFrame({
        "goal": ["Au", "I", "C", "A"],
        "risk": [4.067, 3.045, 2.033, 1.024],
    })


def test_ui_calculation_shows_all_four_values_and_total():
    latex = results_view._total_risk_calculation_latex(_four_goal_results(), "P7")
    assert "R_{P7,\\mathrm{Ges}}" in latex
    assert "R_{P7,\\mathrm{Av}}" in latex
    assert "R_{P7,\\mathrm{Conf}}" in latex
    assert "R_{P7,\\mathrm{Int}}" in latex
    assert "R_{P7,\\mathrm{Au}}" in latex
    for amount in ("1{,}02", "2{,}03", "3{,}04", "4{,}07", "10{,}17"):
        assert amount in latex
    assert r"\boxed{" in latex
    assert r"\begin{aligned}" in latex
    assert r"\\[5pt]" in latex
    assert abs(total_risk(_four_goal_results()) - 10.169) < 1e-10


def test_ui_total_calculation_is_shown_as_four_steps(monkeypatch):
    streamlit = MagicMock()
    steps = []
    monkeypatch.setattr(results_view, "st", streamlit)
    monkeypatch.setattr(results_view, "_calc_step", lambda name, number: steps.append((name, number)))
    results_view._render_total_risk_calculation(_four_goal_results(), "B")

    assert steps == [("Formel", 1), ("Werte", 2), ("Berechnung", 3), ("Ergebnis", 4)]
    assert streamlit.latex.call_count == 2
    assert r"\boxed" in streamlit.latex.call_args_list[1].args[0]
    assert streamlit.metric.call_args.args[0] == "Gesamtrisikowert pro Jahr"
    assert streamlit.metric.call_args.args[1] == "10,17 €"
    table = streamlit.dataframe.call_args.args[0]
    assert table["Schutzziel"].tolist() == [
        "Av – Availability", "Conf – Confidentiality", "Int – Integrity", "Au – Authenticity",
    ]


def test_pdf_calculation_lines_have_four_numeric_summands_and_total():
    for level in ("P7", "B"):
        lines = _total_risk_calculation_math_lines(_four_goal_results(), level)
        assert len(lines) == 3
        assert f"R_{{{level},\\mathrm{{Ges}}}}" in lines[0]
        for goal in ("Av", "Conf", "Int", "Au"):
            assert rf"R_{{{level},\mathrm{{{goal}}}}}" in lines[0]
        for amount in ("1{,}02", "2{,}03", "3{,}04", "4{,}07"):
            assert amount in lines[1]
        assert "10{,}17" in lines[2]
        for line in lines:
            drawing = _math_formula_drawing(line, max_width=700, font_size=9)
            assert drawing.width > 10


def test_process_and_business_sections_embed_calculation():
    from pathlib import Path
    pdf = (Path(__file__).resolve().parents[1] / "core" / "calculations_pdf.py").read_text(encoding="utf-8")
    view = (Path(__file__).resolve().parents[1] / "views" / "results.py").read_text(encoding="utf-8")
    assert '_total_risk_calculation_math_lines(process_rows, process_id)' in pdf
    assert '_total_risk_calculation_math_lines(business_results, "B")' in pdf
    assert '_render_total_risk_calculation(process_rows, f"{process_id}")' in view
    assert '_render_total_risk_calculation(business, "B")' in view
