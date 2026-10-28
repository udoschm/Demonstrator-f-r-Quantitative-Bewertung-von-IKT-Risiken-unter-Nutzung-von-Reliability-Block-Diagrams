"""Prüft eindeutige Schlüssel für Plotly-Diagramme in Streamlit.

Autor: Udo Schmidt
"""

from pathlib import Path
import ast


ROOT = Path(__file__).resolve().parents[1]


def test_every_results_plotly_chart_has_explicit_unique_key():
    """Prüft einen konkreten Anwendungsfall für die eindeutigen Schlüssel der Plotly-Diagramme."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")
    tree = ast.parse(source)

    keys = []
    chart_calls = 0

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue

        func = node.func
        if not (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "st"
            and func.attr == "plotly_chart"
        ):
            continue

        chart_calls += 1
        key_kw = next(
            (kw for kw in node.keywords if kw.arg == "key"),
            None,
        )
        assert key_kw is not None

        if isinstance(key_kw.value, ast.Constant):
            keys.append(str(key_kw.value.value))

    assert chart_calls >= 3
    assert len(keys) == len(set(keys))


def test_simplified_results_chart_keys_are_distinct():
    """Prüft einen konkreten Anwendungsfall für die eindeutigen Schlüssel der Plotly-Diagramme."""
    source = (ROOT / "views" / "results.py").read_text(encoding="utf-8")

    assert 'key="results_business_risk_chart"' in source
    assert 'key="results_process_risk_heatmap"' in source
    assert 'key="results_process_risk_treemap"' in source
