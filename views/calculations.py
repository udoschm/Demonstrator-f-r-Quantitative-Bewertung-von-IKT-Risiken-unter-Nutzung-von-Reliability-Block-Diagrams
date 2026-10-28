"""Stellt die Berechnungsansicht und den Download des ausführlichen Berechnungsberichts dar.

Autor: Udo Schmidt
"""

from __future__ import annotations

import streamlit as st

from core.calculations_pdf import export_calculation_report_pdf
from core.export_signature import model_signature
from core.engine import (
    calculate_business_contributions,
    calculate_business_results,
    calculate_process_results,
)
from core.project_io import safe_project_filename
from core.ui import page_header
from views.results import _has_modeling, _render_calculations



def _calculation_pdf_signature() -> str:
    """Erzeugt eine Signatur der Modelldaten, um veraltete Berechnungs-PDFs zu erkennen."""
    return model_signature(
        st.session_state.business_name,
        st.session_state.components,
        st.session_state.processes,
        st.session_state.direct_usages,
        st.session_state.blocks,
        st.session_state.block_members,
        st.session_state.technical_decompositions,
        st.session_state.technical_members,
    )

def render_calculations() -> None:
    """Zeigt die Berechnungen in der Streamlit-Oberfläche an."""
    page_header(
        "Berechnungen",
        "Bottom-up-Rechenweg vom technischen Eingangswert bis zum Business-Ergebnis.",
        "Nachweis",
    )

    if not _has_modeling():
        st.info("Erstelle zuerst mindestens eine Modellierung.")
        return

    try:
        business = calculate_business_results(
            st.session_state.components,
            st.session_state.direct_usages,
            st.session_state.blocks,
            st.session_state.block_members,
        )
        processes = calculate_process_results(
            st.session_state.processes,
            st.session_state.components,
            st.session_state.direct_usages,
            st.session_state.blocks,
            st.session_state.block_members,
        )
        business_contributions = calculate_business_contributions(
            st.session_state.components,
            st.session_state.direct_usages,
            st.session_state.blocks,
            st.session_state.block_members,
        )
    except ValueError as exc:
        st.error(f"Die Modellierung kann noch nicht vollständig berechnet werden: {exc}")
        return

    current_pdf_signature = _calculation_pdf_signature()

    if (
        st.session_state.get("calculation_report_pdf_signature")
        != current_pdf_signature
    ):
        st.session_state.pop("calculation_report_pdf", None)
        st.session_state.pop("calculation_report_pdf_signature", None)

    spacer_col, export_col = st.columns([4.2, 1.35], vertical_alignment="bottom")

    with export_col:
        if "calculation_report_pdf" not in st.session_state:
            if st.button(
                "PDF erstellen",
                width="stretch",
                key="create_calculation_report_pdf",
            ):
                try:
                    with st.spinner("Berechnungen werden erstellt ..."):
                        calculation_pdf = export_calculation_report_pdf(
                            business_name=st.session_state.business_name,
                            components=st.session_state.components,
                            processes=st.session_state.processes,
                            direct_usages=st.session_state.direct_usages,
                            blocks=st.session_state.blocks,
                            block_members=st.session_state.block_members,
                            technical_decompositions=st.session_state.technical_decompositions,
                            technical_members=st.session_state.technical_members,
                        )
                except Exception as exc:
                    st.warning(f"PDF-Export nicht möglich: {exc}")
                else:
                    st.session_state.calculation_report_pdf = calculation_pdf
                    st.session_state.calculation_report_pdf_signature = (
                        current_pdf_signature
                    )
                    st.rerun()
        else:
            st.download_button(
                "PDF herunterladen",
                data=st.session_state.calculation_report_pdf,
                file_name=safe_project_filename(
                    f"{st.session_state.business_name or 'Projekt'}_Berechnungen",
                    "pdf",
                ),
                mime="application/pdf",
                width="stretch",
                key="download_calculation_report_pdf",
            )

    _render_calculations(
        business,
        business_contributions,
        processes,
        show_intro=False,
    )
