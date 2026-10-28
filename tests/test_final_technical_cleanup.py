"""Prüft die letzten Schutzmaßnahmen rund um technische Zerlegung und Excel-Hinweis."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

import core.state as state


def test_bound_subcomponent_cannot_be_deleted(monkeypatch):
    session_state = SimpleNamespace(
        components=pd.DataFrame([
            {"component_id": "K1", "name": "Parent"},
            {"component_id": "K2", "name": "Child"},
        ]),
        technical_members=pd.DataFrame([
            {"parent_component_id": "K1", "child_component_id": "K2", "weight": pd.NA, "sort_order": 1}
        ]),
    )
    monkeypatch.setattr(state, "st", SimpleNamespace(session_state=session_state))

    with pytest.raises(ValueError, match=r"K2 wird als Unterkomponente von K1 · Parent verwendet"):
        state.delete_component("K2")

    assert set(session_state.components["component_id"]) == {"K1", "K2"}
    assert len(session_state.technical_members) == 1


def test_global_validation_includes_technical_hierarchy():
    source = Path("app.py").read_text(encoding="utf-8")
    start = source.index("_context_findings = validate_model(")
    end = source.index("_context_counts", start)
    call = source[start:end]
    assert "technical_decompositions=st.session_state.technical_decompositions" in call
    assert "technical_members=st.session_state.technical_members" in call


def test_excel_view_warns_that_technical_decomposition_is_not_transferred():
    source = Path("views/excel_tools.py").read_text(encoding="utf-8")
    assert "Technische Zerlegungen werden nicht über Excel übertragen." in source
    assert "JSON-Projektexport" in source
