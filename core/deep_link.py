"""Übernimmt URL-Parameter und öffnet bei Bedarf direkt die passende Ansicht oder Modellierungsstelle.

Autor: Udo Schmidt
"""

from __future__ import annotations

import streamlit as st

from core.config import NAVIGATION


def apply_deep_link() -> None:
    """Übernimmt einmalig einen RBD-Bearbeitungslink in den Session State."""
    params = st.query_params

    target_view = _param(params, "view")
    if not target_view or target_view not in NAVIGATION:
        return

    st.session_state["main_navigation"] = target_view

    if target_view == "Modellierung":
        process_id = _param(params, "process")
        element_type = _param(params, "element_type")
        element_id = _param(params, "element_id")

        if process_id:
            st.session_state["modeling_requested_process_id"] = process_id

        if element_type in {"direct", "block"} and element_id:
            st.session_state["modeling_focus"] = {
                "element_type": element_type,
                "element_id": element_id,
            }

    # Nur die einmaligen Bearbeitungsparameter entfernen.
    # Die persistente rbd_project-ID muss in der URL erhalten bleiben.
    for key in ("view", "process", "element_type", "element_id"):
        try:
            del st.query_params[key]
        except KeyError:
            pass


def _param(params, key: str) -> str | None:
    """Liest einen einzelnen Parameter aus dem Deep-Link aus."""
    value = params.get(key)
    if value is None:
        return None

    if isinstance(value, list):
        if not value:
            return None
        value = value[0]

    value = str(value).strip()
    return value or None
