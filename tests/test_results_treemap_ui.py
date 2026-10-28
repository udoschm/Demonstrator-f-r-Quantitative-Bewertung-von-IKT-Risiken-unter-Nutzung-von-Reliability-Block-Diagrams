"""Prüft die Einbindung der Treemap in die Ergebnisansicht.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_treemap_is_between_business_and_process_overview():
    """Prüft einen konkreten Anwendungsfall für die Einbindung der Risiko-Treemap."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    start = source.index("def render_results() -> None:")
    end = source.index("def _render_dashboard(", start)
    block = source[start:end]

    business = block.index("_render_business_results_compact(")
    treemap = block.index("_render_risk_treemap(")
    process = block.index("_render_process_overview_compact(processes)")

    assert business < treemap < process


def test_results_has_interactive_risk_treemap():
    """Prüft einen konkreten Anwendungsfall für die Einbindung der Risiko-Treemap."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert '"## Risikowert-Treemap"' in source
    assert "process_risk_treemap_figure(" in source
    assert 'key="results_process_risk_treemap"' in source
