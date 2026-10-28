"""Steuert interne Seitenwechsel und Sprünge zu ausgewählten Modellierungselementen.

Autor: Udo Schmidt
"""

from __future__ import annotations

import streamlit as st

from core.config import NAVIGATION


_PENDING_KEY = "_pending_navigation"


def request_navigation(
    view: str,
    *,
    component_id: str | None = None,
    process_id: str | None = None,
    element_type: str | None = None,
    element_id: str | None = None,
    page_mode: str | None = None,
    modeling_mode: str | None = None,
) -> None:
    """Plant einen internen Sprung für den nächsten Streamlit-Run."""
    if view not in NAVIGATION:
        raise ValueError(f"Unbekannte Ansicht: {view}")

    st.session_state[_PENDING_KEY] = {
        "view": view,
        "component_id": component_id,
        "process_id": process_id,
        "element_type": element_type,
        "element_id": element_id,
        "page_mode": page_mode,
        "modeling_mode": modeling_mode,
    }
    st.rerun()


def apply_pending_navigation() -> None:
    """Übernimmt eine vorgemerkte Navigation in den aktuellen Zustand."""
    request = st.session_state.pop(_PENDING_KEY, None)
    if not isinstance(request, dict):
        return

    view = str(request.get("view", "") or "")
    if view not in NAVIGATION:
        return

    st.session_state["main_navigation"] = view

    # Komponenten/Prozesse besitzen keine sichtbare Unter-Navigation mehr.
    # Der page_mode steuert nur, welcher Seiteninhalt im nächsten Run erscheint.
    if view == "Komponenten":
        page_mode = str(request.get("page_mode") or "")
        if page_mode in {"Übersicht", "Neu anlegen", "Bearbeiten"}:
            st.session_state["component_page_mode"] = page_mode

        if request.get("component_id"):
            st.session_state["component_edit_request"] = str(request["component_id"])
            st.session_state["component_page_mode"] = "Bearbeiten"

    if view == "Prozesse":
        page_mode = str(request.get("page_mode") or "")
        if page_mode in {"Übersicht", "Neu anlegen", "Bearbeiten"}:
            st.session_state["process_page_mode"] = page_mode

        if request.get("process_id"):
            st.session_state["process_edit_request"] = str(request["process_id"])
            st.session_state["process_page_mode"] = "Bearbeiten"

    if view == "Modellierung":
        process_id = request.get("process_id")
        element_type = request.get("element_type")
        element_id = request.get("element_id")
        modeling_mode = str(request.get("modeling_mode") or "")

        if process_id:
            st.session_state["modeling_requested_process_id"] = str(process_id)

        # Auch in der Modellierung gibt es keine sichtbare Unter-Navigation.
        # modeling_mode steuert nur, welcher Inhalt im nächsten Run angezeigt wird.
        if modeling_mode in {"Struktur", "Baustein bearbeiten", "Baustein hinzufügen"}:
            st.session_state["modeling_requested_mode"] = modeling_mode

        if element_type in {"direct", "block"} and element_id:
            st.session_state["modeling_focus"] = {
                "element_type": str(element_type),
                "element_id": str(element_id),
            }
            st.session_state["modeling_requested_mode"] = "Baustein bearbeiten"
