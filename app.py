"""Startet die Streamlit-Anwendung und steuert Initialisierung, Navigation und Seitenaufruf.

Autor: Udo Schmidt
"""

import streamlit as st

from core.config import APP_ICON, APP_TITLE, NAVIGATION
from core.deep_link import apply_deep_link
from core.notifications import render_toasts
from core.navigation import apply_pending_navigation
from core.persistence import (
    autosave_current_session,
    has_open_project,
    initialize_persistence,
)
from core.state import initialize_session_state
from core.styles import apply_global_styles
from core.ui import project_context_bar
from core.model_validation import validate_model, validation_counts
from views.calculations import render_calculations
from views.components import render_components
from views.modeling import render_modeling
from views.overview import render_overview
from views.processes import render_processes
from views.projects import render_projects
from views.rbd import render_rbd
from views.results import render_results
from views.validation import render_validation


# Grundkonfiguration der Streamlit-Seite.
st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Session State und Projektspeicher werden vor dem Aufbau der Oberfläche vorbereitet.
initialize_session_state()
initialize_persistence()

if has_open_project():
    apply_deep_link()
else:
    st.session_state["main_navigation"] = "Projekte"

apply_pending_navigation()
apply_global_styles()
render_toasts()

# Zuordnung der Navigationspunkte zu den einzelnen Ansichten.
VIEW_RENDERERS = {
    "Projekte": render_projects,
    "Übersicht": render_overview,
    "Komponenten": render_components,
    "Prozesse": render_processes,
    "Modellierung": render_modeling,
    "Prüfung": render_validation,
    "Ergebnisse": render_results,
    "Berechnungen": render_calculations,
    "RBD": render_rbd,
}

st.title(APP_TITLE)

project_open = has_open_project()
navigation_options = NAVIGATION if project_open else ["Projekte"]

if st.session_state.get("main_navigation") not in navigation_options:
    st.session_state["main_navigation"] = "Projekte" if not project_open else "Übersicht"

selected_view = st.radio(
    "Navigation",
    options=navigation_options,
    horizontal=True,
    label_visibility="collapsed",
    key="main_navigation",
)

if project_open:
    _context_findings = validate_model(
        business_name=st.session_state.business_name,
        components=st.session_state.components,
        processes=st.session_state.processes,
        direct_usages=st.session_state.direct_usages,
        blocks=st.session_state.blocks,
        block_members=st.session_state.block_members,
        technical_decompositions=st.session_state.technical_decompositions,
        technical_members=st.session_state.technical_members,
    )
    _context_counts = validation_counts(_context_findings)

    project_context_bar(
        project_name=st.session_state.business_name,
        component_count=len(st.session_state.components),
        process_count=len(st.session_state.processes),
        validation_errors=_context_counts["error"],
        current_view=selected_view,
    )

st.divider()

if not project_open:
    st.info(
        "Kein Projekt geöffnet. Erstelle ein neues Projekt, öffne ein vorhandenes "
        "oder importiere eine JSON-Datei."
    )

VIEW_RENDERERS[selected_view]()

# Ohne geöffnetes Projekt darf kein leerer Autosave entstehen.
if project_open:
    autosave_current_session()
