"""Prüft die deutsche Zahlen- und Währungsformatierung.

Autor: Udo Schmidt
"""

from pathlib import Path

from core.management_pdf import _currency as management_currency
from core.management_pdf import _percent as management_percent
from core.calculations_pdf import (
    _currency as calculation_currency,
    _decimal as calculation_decimal,
    _percent as calculation_percent,
)
from core.process_visuals import (
    _format_currency as process_currency,
    _format_probability as process_probability,
)


ROOT = Path(__file__).resolve().parents[1]


def test_pdf_formatters_use_german_separators():
    """Prüft einen konkreten Anwendungsfall für die deutsche Zahlenformatierung."""
    assert management_currency(1234567.89) == "1.234.567,89 EUR"
    assert management_percent(0.012345) == "1,2345 %"

    assert calculation_currency(1234567.89) == "1.234.567,89 EUR"
    assert calculation_percent(0.012345) == "1,2345 %"
    assert calculation_decimal(1234.56789, 4) == "1234,5679"


def test_process_chain_currency_has_thousands_dot_and_decimal_comma():
    """Prüft einen konkreten Anwendungsfall für die deutsche Zahlenformatierung."""
    assert process_currency(71719) == "71.719,00 €"
    assert process_currency(3460.5) == "3.460,50 €"
    assert process_probability(0.0102) == "1,02 %"


def test_results_formatters_use_decimal_comma():
    """Prüft einen konkreten Anwendungsfall für die deutsche Zahlenformatierung."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert 'return f"{value * 100:.4f} %".replace(".", ",")' in source
    assert ').replace(".", ",")' in source
    assert 'f"{float(member.weight) * 100:.2f} %".replace(".", ",")' in source
    assert 'f"{float(row.weight) * 100:.2f} %".replace(".", ",")' in source


def test_modeling_formatters_use_decimal_comma():
    """Prüft einen konkreten Anwendungsfall für die deutsche Zahlenformatierung."""
    source = (ROOT / "views" / "modeling.py").read_text(encoding="utf-8")

    assert 'return f"{value * 100:.4f} %".replace(".", ",")' in source
    assert 'f"{float(value) * 100:.2f} %".replace(".", ",")' in source


def test_rbd_rate_uses_decimal_comma():
    """Prüft einen konkreten Anwendungsfall für die deutsche Zahlenformatierung."""
    source = (ROOT / "core" / "rbd_web.py").read_text(encoding="utf-8")

    assert 'f"{float(value):.8f} 1/h".replace(".", ",")' in source


def test_plotly_uses_german_number_separators():
    """Prüft einen konkreten Anwendungsfall für die deutsche Zahlenformatierung."""
    source = (ROOT / "core" / "charts.py").read_text(encoding="utf-8")

    assert 'separators=",."' in source
    assert 'f"{value * 100:.4f} %".replace(".", ",")' in source
