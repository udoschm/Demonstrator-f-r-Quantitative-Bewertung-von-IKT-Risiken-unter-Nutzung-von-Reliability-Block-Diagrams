"""Prüft bereinigte Texte und UI-Elemente.

Autor: Udo Schmidt
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_old_unused_results_renderers_are_removed():
    """Prüft einen konkreten Anwendungsfall für die bereinigte Oberfläche und Ausgabeformate."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    assert "def _render_process_table(" not in source
    assert "def _render_business_metrics(" not in source
    assert "def _goal_result_table(" not in source


def test_lambda_mu_inputs_have_explanatory_help():
    """Prüft einen konkreten Anwendungsfall für die bereinigte Oberfläche und Ausgabeformate."""
    source = (ROOT / "views" / "components.py").read_text(encoding="utf-8")
    assert "1/λ" in source
    assert "1/μ" in source
    assert "Raten pro Stunde [1/h]" not in source


def test_component_card_percentages_use_german_formatter():
    """Prüft einen konkreten Anwendungsfall für die bereinigte Oberfläche und Ausgabeformate."""
    source = (ROOT / "views" / "components.py").read_text(encoding="utf-8")
    assert "def _format_percent_de(" in source
    assert 'f"Av {_format_percent_de(' in source
    assert 'f"Conf {_format_percent_de(' in source
    assert 'f"Int {_format_percent_de(' in source
    assert 'f"Au {_format_percent_de(' in source


def test_weight_sum_messages_use_decimal_comma():
    """Prüft einen konkreten Anwendungsfall für die bereinigte Oberfläche und Ausgabeformate."""
    modeling = (ROOT / "views" / "modeling.py").read_text(encoding="utf-8")
    validation = (ROOT / "core" / "model_validation.py").read_text(encoding="utf-8")
    assert 'formatted_weight_sum = f"{weight_sum:.2f}".replace(".", ",")' in modeling
    assert 'Gewichtssumme: {formatted_weight_sum} %' in modeling
    assert 'f"{float(weights.sum()) * 100:.2f}".replace(".", ",")' in validation
    assert '+ " % statt 100 %."' in validation


def test_management_and_rbd_pdf_are_lazy():
    """Prüft einen konkreten Anwendungsfall für die bereinigte Oberfläche und Ausgabeformate."""
    results = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    rbd = (ROOT / "views" / "rbd.py").read_text(encoding="utf-8")

    assert '"Management PDF erstellen"' in results
    assert '"Management Summary herunterladen"' in results
    assert "management_pdf_data" in results
    assert '"RBD-PDF erstellen"' in rbd
    assert '"RBD-PDF herunterladen"' in rbd
    assert "rbd_pdf_data" in rbd


def test_calculation_pdf_weights_have_two_decimals():
    """Prüft einen konkreten Anwendungsfall für die bereinigte Oberfläche und Ausgabeformate."""
    source = (ROOT / "core" / "calculations_pdf.py").read_text(encoding="utf-8")
    assert "def _weight_percent(" in source
    assert ':.2f} %' in source
