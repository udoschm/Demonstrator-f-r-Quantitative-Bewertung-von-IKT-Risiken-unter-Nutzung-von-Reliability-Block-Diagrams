"""Prüft die Trennung technischer und prozessbezogener Rechenschritte.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_technical_and_process_sections_are_separate():
    """Prüft einen konkreten Anwendungsfall für die Trennung von technischer und Prozessebene."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert "def _render_bottom_up_technical_blocks_compact()" in source
    assert "def _render_bottom_up_process_values_compact(" in source
    assert '"## 03 · Technische Bausteine"' in source
    assert '"## 04 · Prozesswerte"' in source
    assert "02–03 · Technische Bausteine und Prozesswerte" not in source


def test_technical_section_only_renders_technical_calculations():
    """Prüft einen konkreten Anwendungsfall für die Trennung von technischer und Prozessebene."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    start = source.index("def _render_bottom_up_technical_blocks_compact()")
    end = source.index("def _render_bottom_up_process_values_compact(", start)
    block = source[start:end]

    assert "_render_direct_usage_compact(" in block
    assert "_render_block_compact(" in block
    assert "_render_process_aggregation_compact(" not in block


def test_process_section_reuses_results_without_repeating_technical_math():
    """Prüft einen konkreten Anwendungsfall für die Trennung von technischer und Prozessebene."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    start = source.index("def _render_bottom_up_process_values_compact(")
    end = source.index("def _render_process_input_summary_compact(", start)
    block = source[start:end]

    assert "_render_process_input_summary_compact(process_id)" in block
    assert "_render_process_aggregation_compact(process_id, processes)" in block
    assert "_render_direct_usage_compact(" not in block
    assert "_render_block_compact(" not in block


def test_process_input_summary_contains_technical_results():
    """Prüft einen konkreten Anwendungsfall für die Trennung von technischer und Prozessebene."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    start = source.index("def _render_process_input_summary_compact(")
    end = source.index("def _render_process_result_summary(", start)
    block = source[start:end]

    assert '"Baustein"' in block
    assert '"Probability"' in block
    assert '"Impact"' in block
    assert '"Risikowert"' in block
    assert "calculate_direct_usage(" in block
    assert "block_trace(" in block


def test_jump_navigation_separates_steps_02_and_03():
    """Prüft einen konkreten Anwendungsfall für die Trennung von technischer und Prozessebene."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert 'href="#calc-technical"' in source
    assert '<span>03</span>Bausteine' in source
    assert 'href="#calc-processes"' in source
    assert '<span>04</span>Prozesswerte' in source
