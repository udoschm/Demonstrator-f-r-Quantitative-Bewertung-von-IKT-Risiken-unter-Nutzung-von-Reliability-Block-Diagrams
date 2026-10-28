"""Prüft, dass entfernte Erläuterungstexte nicht erneut angezeigt werden.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_components_page_has_no_lambda_mu_explanation_caption():
    """Prüft einen konkreten Anwendungsfall für die bereinigte Komponentenansicht."""
    source = (ROOT / "views" / "components.py").read_text(encoding="utf-8")

    assert "λ beschreibt, wie häufig Ausfälle auftreten" not in source
    assert "Beide Werte sind Raten pro Stunde [1/h]" not in source
