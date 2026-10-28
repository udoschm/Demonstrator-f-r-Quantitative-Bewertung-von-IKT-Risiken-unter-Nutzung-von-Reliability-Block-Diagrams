"""Prüft, dass nicht verwendete MTBF-Darstellungen entfernt bleiben.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_mtbf_is_removed_from_runtime_code():
    """Prüft einen konkreten Anwendungsfall für die ausschließliche Verwendung von Lambda und Mu."""
    components = (ROOT / "views" / "components.py").read_text(encoding="utf-8")
    calculations = (ROOT / "core" / "calculations.py").read_text(encoding="utf-8")

    assert "MTBF" not in components
    assert "mtbf" not in components.lower()
    assert "rates_from_mtbf_mttr" not in calculations


def test_availability_uses_lambda_and_mu_only():
    """Prüft einen konkreten Anwendungsfall für die ausschließliche Verwendung von Lambda und Mu."""
    components = (ROOT / "views" / "components.py").read_text(encoding="utf-8")

    assert "Ausfallrate λ [1/h]" in components
    assert "Wiederherstellungsrate μ [1/h]" in components
    assert 'options=["λ / μ", "MTBF / MTTR"]' not in components
