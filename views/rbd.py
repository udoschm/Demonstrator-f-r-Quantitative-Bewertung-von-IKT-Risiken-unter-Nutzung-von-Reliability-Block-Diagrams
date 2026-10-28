"""Zeigt die interaktive RBD-Darstellung und stellt den RBD-PDF-Export bereit.

Autor: Udo Schmidt
"""

from __future__ import annotations

import inspect

import streamlit as st

from core.engine import calculate_business_results, calculate_process_results
from core.export_signature import model_signature
from core.project_io import safe_project_filename
from core.rbd_pdf import export_rbd_pdf
from core.rbd_web import full_rbd_page_html
from core.ui import page_header


def render_rbd() -> None:
    """Zeigt das interaktive Reliability Block Diagram des aktuellen Projekts an."""
    page_header(
        "RBD",
        "Businessobjekt-, Prozess-, technische und optionale technische Detailebene in einer RBD-Ansicht.",
        "Visualisierung",
    )

    processes = st.session_state.processes.sort_values("sort_order").reset_index(drop=True)
    if processes.empty:
        st.info("Noch keine Prozessschritte vorhanden.")
        return

    try:
        process_results = calculate_process_results(
            processes=st.session_state.processes,
            components=st.session_state.components,
            direct_usages=st.session_state.direct_usages,
            blocks=st.session_state.blocks,
            block_members=st.session_state.block_members,
        )
        business_results = calculate_business_results(
            components=st.session_state.components,
            direct_usages=st.session_state.direct_usages,
            blocks=st.session_state.blocks,
            block_members=st.session_state.block_members,
        )
    except ValueError as exc:
        st.error(
            "Die Modellierung kann noch nicht vollständig dargestellt werden: "
            f"{exc}"
        )
        return

    info_1, info_2, info_3, export_col = st.columns([1, 1, 1, 1.35])
    info_1.metric("Prozesse", len(processes))
    info_2.metric("Technische Bausteine", len(st.session_state.components))
    info_3.metric("Z-Blöcke", len(st.session_state.blocks))

    with export_col:
        st.write("")
        signature = model_signature(
            st.session_state.business_name,
            st.session_state.components,
            st.session_state.processes,
            st.session_state.direct_usages,
            st.session_state.blocks,
            st.session_state.block_members,
            st.session_state.technical_decompositions,
            st.session_state.technical_members,
        )
        if st.session_state.get("rbd_pdf_signature") != signature:
            st.session_state.pop("rbd_pdf_data", None)
            st.session_state.pop("rbd_pdf_signature", None)

        if "rbd_pdf_data" not in st.session_state:
            if st.button(
                "RBD-PDF erstellen",
                width="stretch",
                key="create_rbd_pdf",
            ):
                try:
                    with st.spinner("RBD-PDF wird erstellt ..."):
                        pdf_data = export_rbd_pdf(
                            business_name=st.session_state.business_name,
                            processes=st.session_state.processes,
                            components=st.session_state.components,
                            direct_usages=st.session_state.direct_usages,
                            blocks=st.session_state.blocks,
                            block_members=st.session_state.block_members,
                            technical_decompositions=st.session_state.technical_decompositions,
                            technical_members=st.session_state.technical_members,
                        )
                except Exception as exc:
                    st.warning(f"PDF-Export ist aktuell nicht möglich: {exc}")
                else:
                    st.session_state.rbd_pdf_data = pdf_data
                    st.session_state.rbd_pdf_signature = signature
                    st.rerun()
        else:
            st.download_button(
                "RBD-PDF herunterladen",
                data=st.session_state.rbd_pdf_data,
                file_name=safe_project_filename(
                    st.session_state.business_name or "rbd_export",
                    "pdf",
                ),
                mime="application/pdf",
                width="stretch",
                key="download_rbd_pdf",
            )

    html = full_rbd_page_html(
        business_name=st.session_state.business_name,
        processes=processes,
        process_results=process_results,
        business_results=business_results,
        components=st.session_state.components,
        direct_usages=st.session_state.direct_usages,
        blocks=st.session_state.blocks,
        block_members=st.session_state.block_members,
        technical_decompositions=st.session_state.technical_decompositions,
        technical_members=st.session_state.technical_members,
    )

    # Seit Streamlit 1.52 kann st.html JavaScript direkt und ohne iframe ausführen.
    # Bei einer älteren Installation bleibt das vollständige RBD sichtbar; nur die Klickdetails fehlen.
    html_parameters = inspect.signature(st.html).parameters
    if "unsafe_allow_javascript" in html_parameters:
        st.html(
            html,
            width="stretch",
            unsafe_allow_javascript=True,
        )
    else:
        st.html(html, width="stretch")
        st.caption(
            "Hinweis: Für klickbare RBD-Details wird Streamlit 1.52 oder neuer benötigt."
        )
