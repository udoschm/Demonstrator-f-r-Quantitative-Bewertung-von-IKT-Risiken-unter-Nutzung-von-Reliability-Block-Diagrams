"""Enthält wiederverwendbare kleine UI-Bausteine für Überschriften, Statusanzeigen und Kontextinformationen.

Autor: Udo Schmidt
"""

from __future__ import annotations

from html import escape

import streamlit as st


def page_header(title: str, description: str, eyebrow: str | None = None) -> None:
    """Zeigt die einheitliche Kopfzeile einer Streamlit-Seite an."""
    eyebrow_html = (
        f'<div class="ui-eyebrow">{escape(eyebrow)}</div>'
        if eyebrow
        else ""
    )
    st.html(
        f"""
        <div class="ui-page-header">
            {eyebrow_html}
            <div class="ui-page-title">{escape(title)}</div>
            <div class="ui-page-description">{escape(description)}</div>
        </div>
        """
    )


def section_intro(title: str, description: str | None = None) -> None:
    """Erzeugt intro für den Berechnungsbericht."""
    description_html = (
        f'<div class="ui-section-description">{escape(description)}</div>'
        if description
        else ""
    )
    st.html(
        f"""
        <div class="ui-section-intro">
            <div class="ui-section-title">{escape(title)}</div>
            {description_html}
        </div>
        """
    )


def small_status(label: str, value: str) -> str:
    """Zeigt einen kompakten Statushinweis in der Oberfläche an."""
    return (
        '<div class="ui-status">'
        f'<span>{escape(label)}</span>'
        f'<strong>{escape(value)}</strong>'
        '</div>'
    )


def workflow_bar(
    *,
    component_count: int,
    process_count: int,
    modeled_processes: int,
    total_processes: int,
    validation_errors: int | None = None,
) -> None:
    """Zeigt den Bearbeitungsfortschritt des aktuellen Projekts an."""
    model_value = (
        f"{modeled_processes}/{total_processes}"
        if total_processes
        else "0/0"
    )
    validation_value = (
        "–"
        if validation_errors is None
        else ("OK" if validation_errors == 0 else f"{validation_errors} Fehler")
    )

    st.html(
        f"""
        <div class="ui-workflow-bar">
            {small_status("Komponenten", str(component_count))}
            {small_status("Prozesse", str(process_count))}
            {small_status("Modelliert", model_value)}
            {small_status("Prüfung", validation_value)}
        </div>
        """
    )



def project_context_bar(
    *,
    project_name: str,
    component_count: int,
    process_count: int,
    validation_errors: int,
    current_view: str,
) -> None:
    """Kompakte, globale Orientierung für das aktuell geöffnete Projekt."""
    from core.navigation import request_navigation

    name = escape(project_name.strip() or "Unbenanntes Projekt")
    validation = (
        "Prüfung OK"
        if validation_errors == 0
        else f"{validation_errors} Fehler"
    )

    left, right = st.columns([8.8, 1.2], vertical_alignment="center")

    with left:
        st.html(
            f"""
            <div class="ui-project-context">
                <div class="ui-project-context-main">
                    <span class="ui-project-context-label">Projekt</span>
                    <strong>{name}</strong>
                </div>
                <div class="ui-project-context-meta">
                    <span>Gespeichert</span>
                    <span>{component_count} Komponenten</span>
                    <span>{process_count} Prozesse</span>
                    <span>{escape(validation)}</span>
                </div>
            </div>
            """
        )

    with right:
        if st.button(
            "Projekte",
            width="stretch",
            disabled=current_view == "Projekte",
            key="global_project_switch",
        ):
            request_navigation("Projekte")
