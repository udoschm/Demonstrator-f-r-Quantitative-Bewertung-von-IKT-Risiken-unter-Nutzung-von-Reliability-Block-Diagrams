"""Prüft die bereinigten Beschriftungen der Treemap.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_treemap_caption_is_removed():
    """Prüft einen konkreten Anwendungsfall für die Beschriftungen in Treemap und Heatmap."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "Schutzziel → Prozess → technischer Baustein." not in source
    assert "Die Fläche entspricht dem Risk." not in source


def test_process_overview_is_renamed_to_heat_map():
    """Prüft einen konkreten Anwendungsfall für die Beschriftungen in Treemap und Heatmap."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert 'st.markdown("## Heat Map")' in source
    assert 'st.markdown("## Prozessübersicht")' not in source
