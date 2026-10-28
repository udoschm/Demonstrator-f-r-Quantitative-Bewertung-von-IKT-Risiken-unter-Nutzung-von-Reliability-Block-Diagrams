"""Stellt die Projektverwaltung mit Anlegen, Öffnen, Import, Export und Löschen bereit.

Autor: Udo Schmidt
"""

from __future__ import annotations

import datetime as dt
import streamlit as st

from core.notifications import queue_toast
from core.persistence import (
    autosave_current_session,
    close_current_project,
    current_project_id,
    delete_saved_project,
    has_open_project,
    list_saved_projects,
    open_imported_project,
    start_new_empty_project,
    switch_to_saved_project,
)
from core.project_io import (
    apply_project_to_session_state,
    export_project_json,
    import_project_json,
    safe_project_filename,
)
from core.ui import page_header, section_intro


def render_projects() -> None:
    """Zeigt die Projekte in der Streamlit-Oberfläche an."""
    page_header(
        "Projekte",
        "Projekte anlegen, öffnen, löschen sowie als JSON importieren und exportieren.",
        "Projektverwaltung",
    )

    section_intro(
        "Projektübersicht",
        "Gespeicherte Projekte.",
    )
    _render_project_overview()

    section_intro(
        "Projektaktionen",
        "Neues Projekt sowie JSON-Import und -Export.",
    )
    with st.container(border=True):
        _render_project_file_tools()


def _render_project_overview() -> None:
    """Zeigt die Projektübersicht in der Streamlit-Oberfläche an."""
    if has_open_project():
        autosave_current_session()

    projects = list_saved_projects()
    current_id = current_project_id()

    if not projects:
        with st.container(border=True):
            st.markdown("#### Noch kein Projekt vorhanden")
            st.write(
                "Erstelle ein neues Projekt oder importiere eine JSON-Datei."
            )
            if st.button(
                "＋ Neues Projekt",
                type="primary",
                width="stretch",
                key="empty_state_new_project",
            ):
                start_new_empty_project()
                st.rerun()
        return

    search = st.text_input(
        "Projekte durchsuchen",
        placeholder="Projektname oder ID",
        key="project_search",
    ).strip().lower()

    filtered = [
        project
        for project in projects
        if not search
        or search in str(project["business_name"]).lower()
        or search in str(project["project_id"]).lower()
    ]

    st.caption(
        f"{len(filtered)} von {len(projects)} gespeicherten Projekten"
        if search
        else f"{len(projects)} gespeicherte Projekte"
    )

    if not filtered:
        st.info("Für die Suche wurde kein Projekt gefunden.")
        return

    for start in range(0, len(filtered), 2):
        columns = st.columns(2, gap="medium")
        for offset, project in enumerate(filtered[start : start + 2]):
            with columns[offset]:
                _render_project_card(project, current_id)


def _render_project_card(project: dict, current_id: str | None) -> None:
    """Zeigt eine Projektkarte in der Streamlit-Oberfläche an."""
    project_id = str(project["project_id"])
    is_current = project_id == current_id
    modified = dt.datetime.fromtimestamp(
        float(project["modified_at"])
    ).strftime("%d.%m.%Y · %H:%M")

    with st.container(border=True):
        title = str(project["business_name"] or "Unbenanntes Projekt")
        status = " · **Aktuell geöffnet**" if is_current else ""

        st.markdown(f"#### {title}{status}")
        st.caption(
            f"ID {project_id[:8]} · zuletzt gespeichert {modified}"
        )

        m1, m2, m3 = st.columns(3)
        m1.metric("Komponenten", int(project["component_count"]))
        m2.metric("Prozesse", int(project["process_count"]))
        m3.metric("Z-Blöcke", int(project["block_count"]))

        open_col, delete_col = st.columns([1, 1])

        with open_col:
            if is_current:
                if st.button(
                    "Projekt schließen",
                    width="stretch",
                    key=f"close_project_{project_id}",
                ):
                    close_current_project()
                    st.rerun()
            else:
                if st.button(
                    "Projekt öffnen",
                    type="primary",
                    width="stretch",
                    key=f"open_project_{project_id}",
                ):
                    try:
                        switch_to_saved_project(project_id)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

        with delete_col:
            if st.button(
                "Löschen",
                width="stretch",
                key=f"delete_project_dialog_{project_id}",
            ):
                _delete_project_dialog(project_id, title, is_current)


@st.dialog("Projekt löschen?")
def _delete_project_dialog(
    project_id: str,
    project_name: str,
    is_current: bool,
) -> None:
    """Zeigt den Bestätigungsdialog zum Löschen eines Projekts an."""
    st.write(f"**{project_name}** wirklich löschen?")
    if is_current:
        st.warning(
            "Das geöffnete Projekt wird gelöscht."
        )
    else:
        st.caption("Das Löschen kann nicht rückgängig gemacht werden.")

    cancel_col, delete_col = st.columns(2)
    with cancel_col:
        if st.button("Abbrechen", width="stretch", key=f"cancel_project_delete_{project_id}"):
            st.rerun()

    with delete_col:
        if st.button(
            "Endgültig löschen",
            type="primary",
            width="stretch",
            key=f"confirm_project_delete_{project_id}",
        ):
            try:
                delete_saved_project(project_id)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))


def _render_project_file_tools() -> None:
    """Zeigt die Funktionen für Projektdateien in der Streamlit-Oberfläche an."""
    tab_new, tab_export, tab_json_import = st.tabs(
        ["Neu", "JSON-Export", "JSON-Import"]
    )

    with tab_new:
        st.write(
            "Erstellt ein neues leeres Projekt. "
            "Das aktuelle Projekt wird vorher gespeichert."
        )

        if st.button(
            "＋ Neues leeres Projekt",
            type="primary",
            width="stretch",
            key="create_new_empty_project",
        ):
            if has_open_project():
                _new_project_dialog()
            else:
                start_new_empty_project()
                st.rerun()

    with tab_export:
        if not has_open_project():
            st.info("Öffne zuerst ein Projekt, um es zu exportieren.")
        else:
            st.markdown("#### JSON-Export")
            try:
                json_data = export_project_json()
            except Exception as exc:
                st.error(f"JSON-Export konnte nicht vorbereitet werden: {exc}")
            else:
                st.download_button(
                    "JSON herunterladen",
                    data=json_data,
                    file_name=safe_project_filename(
                        st.session_state.business_name,
                        "json",
                    ),
                    mime="application/json",
                    width="stretch",
                    key="download_project_json",
                )
                st.caption(
                    "Die JSON-Datei enthält das vollständige Projekt mit "
                    "Komponenten, Prozessen und Modellierung."
                )


    with tab_json_import:
        uploaded_file = st.file_uploader(
            "JSON-Projektdatei",
            type=["json"],
            accept_multiple_files=False,
            key="project_import_file",
        )

        project_open = has_open_project()

        if st.button(
            "Projekt importieren",
            width="stretch",
            disabled=uploaded_file is None,
            key="import_project_json_button",
        ):
            try:
                with st.spinner("Projekt wird importiert und geprüft ..."):
                    project = import_project_json(uploaded_file.getvalue())

                    if project_open:
                        st.session_state["_pending_import_project"] = project
                    else:
                        open_imported_project(project)

                if project_open:
                    _import_overwrite_dialog()
                else:
                    st.rerun()
            except ValueError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Projekt konnte nicht importiert werden: {exc}")



@st.dialog("Neues Projekt erstellen?")
def _new_project_dialog() -> None:
    """Zeigt den Dialog zum Anlegen eines neuen Projekts an."""
    st.write(
        "Das aktuell geöffnete Projekt wird automatisch gespeichert und bleibt "
        "in der Projektübersicht erhalten."
    )
    cancel_col, create_col = st.columns(2)

    with cancel_col:
        if st.button("Abbrechen", width="stretch", key="cancel_new_project"):
            st.rerun()

    with create_col:
        if st.button(
            "Neues Projekt erstellen",
            type="primary",
            width="stretch",
            key="confirm_new_project",
        ):
            start_new_empty_project()
            st.rerun()


@st.dialog("Projekt importieren?")
def _import_overwrite_dialog() -> None:
    """Zeigt den Bestätigungsdialog zum Überschreiben eines Projekts beim JSON-Import an."""
    st.warning(
        "Der Import ersetzt das aktuell geöffnete Projekt. "
        "Der bisherige Stand wurde vorher gespeichert."
    )
    cancel_col, import_col = st.columns(2)

    with cancel_col:
        if st.button("Abbrechen", width="stretch", key="cancel_import_overwrite"):
            st.session_state.pop("_pending_import_project", None)
            st.rerun()

    with import_col:
        if st.button(
            "Importieren",
            type="primary",
            width="stretch",
            key="confirm_import_overwrite",
        ):
            project = st.session_state.pop("_pending_import_project", None)
            if isinstance(project, dict):
                apply_project_to_session_state(project)
                autosave_current_session()
                queue_toast("Projekt wurde importiert.", icon="📥")
            st.rerun()
