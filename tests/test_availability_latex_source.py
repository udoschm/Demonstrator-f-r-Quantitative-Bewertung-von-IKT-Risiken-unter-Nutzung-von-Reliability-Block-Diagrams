"""Prüft die Availability-Formeln in der LaTeX-Ausgabe.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_results_source_has_no_formfeed_control_character():
    """Prüft einen konkreten Anwendungsfall für die LaTeX-Darstellung der Availability-Berechnung."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    assert "\x0c" not in source


def test_availability_example_uses_safe_raw_fraction_string():
    """Prüft einen konkreten Anwendungsfall für die LaTeX-Darstellung der Availability-Berechnung."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    assert "def _availability_example_latex(" in source
    assert 'rf"\\frac{{{_latex_decimal(failure_rate)}}}"' in source
    assert "_availability_example_latex(" in source


def test_latex_decimal_keeps_visual_german_comma():
    """Prüft einen konkreten Anwendungsfall für die LaTeX-Darstellung der Availability-Berechnung."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    assert 'return f"{integer}{{,}}{fraction}"' in source
