"""Verknüpft die Streamlit-Sitzung mit gespeicherten Projekten und übernimmt das automatische Speichern.

Autor: Udo Schmidt
"""

from __future__ import annotations

import os
import uuid

import streamlit as st

from core.config import NAVIGATION
from core.notifications import queue_toast
from core.persistence_store import (
    AUTOSAVE_VERSION,
    autosave_path,
    list_autosave_projects,
    read_autosave_payload,
    safe_project_id,
    write_autosave_payload,
)
from core.project_io import (
    apply_project_to_session_state,
    project_from_session_state,
)
from core.state import initialize_session_state


PROJECT_QUERY_KEY = "rbd_project"
_SESSION_PROJECT_KEY = "_persistent_project_id"
_SESSION_RESTORED_KEY = "_autosave_restored_project"


# Beim Start wird nur ein gültig referenziertes Projekt aus dem lokalen Speicher geöffnet.
def initialize_persistence() -> str | None:
    """
    Öffnet nur dann ein Projekt, wenn die URL eine gültige gespeicherte
    Projekt-ID enthält. Ohne Projekt-ID bleibt die App im Projektmanager.
    """
    project_id = _resolve_project_id()

    if project_id is None:
        st.session_state.pop(_SESSION_PROJECT_KEY, None)
        st.session_state.pop(_SESSION_RESTORED_KEY, None)
        return None

    payload = read_autosave_payload(project_id)
    if payload is None:
        # Veraltete / gelöschte Projekt-URL -> zurück in die Projektverwaltung.
        st.session_state.pop(_SESSION_PROJECT_KEY, None)
        st.session_state.pop(_SESSION_RESTORED_KEY, None)
        try:
            del st.query_params[PROJECT_QUERY_KEY]
        except KeyError:
            pass
        return None

    st.session_state[_SESSION_PROJECT_KEY] = project_id

    if st.session_state.get(_SESSION_RESTORED_KEY) == project_id:
        return project_id

    try:
        project = payload.get("project")
        if isinstance(project, dict):
            apply_project_to_session_state(project)

        ui = payload.get("ui", {})
        last_view = str(ui.get("main_navigation", "") or "")
        if last_view in NAVIGATION:
            st.session_state["main_navigation"] = last_view
    except Exception:
        _quarantine_autosave(project_id)
        st.session_state.pop(_SESSION_PROJECT_KEY, None)
        st.session_state.pop(_SESSION_RESTORED_KEY, None)
        try:
            del st.query_params[PROJECT_QUERY_KEY]
        except KeyError:
            pass
        return None

    st.session_state[_SESSION_RESTORED_KEY] = project_id
    return project_id


def autosave_current_session() -> bool:
    """
    Speichert das aktuell geöffnete Projekt.
    Ohne geöffnetes Projekt wird bewusst nichts angelegt.
    """
    project_id = current_project_id()
    if project_id is None:
        return False

    payload = {
        "autosave_version": AUTOSAVE_VERSION,
        "project": project_from_session_state(),
        "ui": {
            "main_navigation": str(
                st.session_state.get("main_navigation", "Übersicht")
            ),
        },
    }

    write_autosave_payload(project_id, payload)
    return True


def has_open_project() -> bool:
    """Prüft, ob aktuell ein Projekt geöffnet ist."""
    return current_project_id() is not None


def current_project_id() -> str | None:
    """Liefert die ID des aktuell geöffneten Projekts."""
    existing = safe_project_id(st.session_state.get(_SESSION_PROJECT_KEY))
    if existing:
        return existing

    query_value = st.query_params.get(PROJECT_QUERY_KEY)
    if isinstance(query_value, list):
        query_value = query_value[0] if query_value else None

    project_id = safe_project_id(query_value)
    if project_id and read_autosave_payload(project_id) is not None:
        st.session_state[_SESSION_PROJECT_KEY] = project_id
        return project_id

    return None


def start_new_empty_project() -> str:
    """Speichert das aktuelle Projekt und öffnet anschließend ein neues leeres Projekt."""
    if has_open_project():
        autosave_current_session()

    new_project_id = uuid.uuid4().hex[:20]

    st.session_state.clear()
    st.query_params.clear()
    st.query_params[PROJECT_QUERY_KEY] = new_project_id

    st.session_state[_SESSION_PROJECT_KEY] = new_project_id
    st.session_state[_SESSION_RESTORED_KEY] = new_project_id

    initialize_session_state()
    st.session_state["main_navigation"] = "Übersicht"
    queue_toast("Neues leeres Projekt wurde erstellt.", icon="✨")

    autosave_current_session()
    return new_project_id


def open_imported_project(project: dict) -> str:
    """
    Importiert ein Projekt in einen neuen Projekt-Slot und öffnet ihn.
    Das aktuell geöffnete Projekt wird vorher automatisch gespeichert.
    """
    if has_open_project():
        autosave_current_session()

    new_project_id = uuid.uuid4().hex[:20]

    st.session_state.clear()
    st.query_params.clear()
    st.query_params[PROJECT_QUERY_KEY] = new_project_id

    st.session_state[_SESSION_PROJECT_KEY] = new_project_id
    st.session_state[_SESSION_RESTORED_KEY] = new_project_id

    initialize_session_state()
    apply_project_to_session_state(project)
    st.session_state["main_navigation"] = "Übersicht"
    queue_toast("Projekt wurde importiert und geöffnet.", icon="📥")

    autosave_current_session()
    return new_project_id


def list_saved_projects() -> list[dict]:
    """Liest die gespeicherten Projekte ein und liefert ihre Kurzinformationen."""
    return list_autosave_projects()


def switch_to_saved_project(project_id: str) -> None:
    """Sichert das aktuelle Projekt und öffnet anschließend den gewählten Autosave."""
    project_id = safe_project_id(project_id)
    if not project_id:
        raise ValueError("Ungültige Projekt-ID.")

    if read_autosave_payload(project_id) is None:
        raise ValueError("Das ausgewählte Projekt ist nicht mehr vorhanden.")

    current_id = current_project_id()
    if project_id == current_id:
        return

    if current_id is not None:
        autosave_current_session()

    st.session_state.clear()
    st.query_params.clear()
    st.query_params[PROJECT_QUERY_KEY] = project_id

    # Beim nächsten Run wird der Autosave geladen.
    st.session_state[_SESSION_PROJECT_KEY] = project_id
    queue_toast("Projekt wurde geöffnet.", icon="📂")


def close_current_project() -> None:
    """Speichert das Projekt und kehrt anschließend in die Projektverwaltung zurück."""
    if has_open_project():
        autosave_current_session()

    st.session_state.clear()
    st.query_params.clear()
    initialize_session_state()
    st.session_state["main_navigation"] = "Projekte"
    queue_toast("Projekt wurde geschlossen.", icon="💾")


def delete_saved_project(project_id: str) -> None:
    """
    Löscht einen Autosave. Wird das aktuell geöffnete Projekt gelöscht,
    bleibt danach bewusst kein Projekt geöffnet.
    """
    project_id = safe_project_id(project_id)
    if not project_id:
        raise ValueError("Ungültige Projekt-ID.")

    target = autosave_path(project_id)
    if not target.exists():
        raise ValueError("Das ausgewählte Projekt ist nicht mehr vorhanden.")

    is_current = project_id == current_project_id()

    try:
        target.unlink()
    except OSError as exc:
        raise ValueError(f"Projekt konnte nicht gelöscht werden: {exc}") from exc

    if not is_current:
        queue_toast("Projekt wurde gelöscht.", icon="🗑️")
        return

    st.session_state.clear()
    st.query_params.clear()
    initialize_session_state()
    st.session_state["main_navigation"] = "Projekte"
    queue_toast("Projekt wurde gelöscht.", icon="🗑️")


def _resolve_project_id() -> str | None:
    """Ermittelt Projekt ID aus den vorhandenen Eingaben."""
    existing = safe_project_id(st.session_state.get(_SESSION_PROJECT_KEY))
    if existing:
        return existing

    query_value = st.query_params.get(PROJECT_QUERY_KEY)
    if isinstance(query_value, list):
        query_value = query_value[0] if query_value else None

    return safe_project_id(query_value)


def _quarantine_autosave(project_id: str) -> None:
    """Verschiebt eine beschädigte Autosave-Datei aus dem normalen Projektbestand."""
    source = autosave_path(project_id)
    if not source.exists():
        return

    quarantine = source.with_suffix(".invalid.json")
    try:
        os.replace(source, quarantine)
    except OSError:
        pass
