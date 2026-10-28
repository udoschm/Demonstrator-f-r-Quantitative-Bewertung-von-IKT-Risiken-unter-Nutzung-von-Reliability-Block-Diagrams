"""Zeigt die Übersicht des geöffneten Projekts und den aktuellen Bearbeitungsstatus an.

Autor: Udo Schmidt
"""

from __future__ import annotations

import streamlit as st

from core.model_validation import validate_model, validation_counts
from core.ui import page_header, section_intro, workflow_bar
from views.excel_tools import render_excel_tools


def render_overview() -> None:
    """Zeigt die Übersicht des geöffneten Projekts in der Streamlit-Oberfläche an."""
    page_header(
        "Übersicht",
        "Status des aktuellen Projekts.",
        "Projekt",
    )

    with st.container(border=True):
        business_name = st.text_input(
            "Businessobjekt",
            value=st.session_state.business_name,
            placeholder="z. B. Anormale IKT-bezogene Aktivitäten erkennen und behandeln",
            help="Name des betrachteten Businessobjekts.",
        )
        st.session_state.business_name = business_name

    _render_status()
    _render_next_step()

    section_intro(
        "Excel Import",
        "Projektdaten über die Excel-Vorlage ergänzen oder aktualisieren.",
    )
    with st.container(border=True):
        render_excel_tools()


def _render_status() -> None:
    """Zeigt den aktuellen Projektstatus in der Streamlit-Oberfläche an."""
    modeled_processes = set(st.session_state.direct_usages["process_id"].astype(str))
    modeled_processes.update(st.session_state.blocks["process_id"].astype(str))
    total_processes = len(st.session_state.processes)

    findings = validate_model(
        business_name=st.session_state.business_name,
        components=st.session_state.components,
        processes=st.session_state.processes,
        direct_usages=st.session_state.direct_usages,
        blocks=st.session_state.blocks,
        block_members=st.session_state.block_members,
        technical_decompositions=st.session_state.technical_decompositions,
        technical_members=st.session_state.technical_members,
    )
    counts = validation_counts(findings)

    workflow_bar(
        component_count=len(st.session_state.components),
        process_count=total_processes,
        modeled_processes=len(modeled_processes),
        total_processes=total_processes,
        validation_errors=counts["error"],
    )


def _render_next_step() -> None:
    """Zeigt den nächsten sinnvollen Arbeitsschritt in der Streamlit-Oberfläche an."""
    if st.session_state.components.empty:
        st.info("Lege als Nächstes die technischen Komponenten an.")
        return

    if st.session_state.processes.empty:
        st.info("Lege als Nächstes die Prozessschritte an.")
        return

    modeled = set(st.session_state.direct_usages["process_id"].astype(str))
    modeled.update(st.session_state.blocks["process_id"].astype(str))

    if len(modeled) < len(st.session_state.processes):
        st.info(
            "Als Nächstes die Prozesse unter **Modellierung** "
            "mit den technischen Bausteinen verknüpfen."
        )
        return

    st.success(
        "Die Grundmodellierung ist vollständig. Danach kannst du **Prüfung**, "
        "**Ergebnisse**, **Berechnungen** und **RBD** verwenden."
    )
