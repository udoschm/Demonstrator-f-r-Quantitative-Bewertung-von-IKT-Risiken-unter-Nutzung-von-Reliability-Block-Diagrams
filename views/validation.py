"""Zeigt die Ergebnisse der Modellprüfung und Verweise auf fehlerhafte Stellen an.

Autor: Udo Schmidt
"""

from __future__ import annotations

import re

import streamlit as st

from core.model_validation import validate_model, validation_counts
from core.navigation import request_navigation
from core.ui import page_header


SEVERITY_LABELS = {
    "error": "Fehler",
    "warning": "Warnung",
    "info": "Hinweis",
    "ok": "OK",
}

SEVERITY_ICONS = {
    "error": "⛔",
    "warning": "⚠️",
    "info": "ℹ️",
    "ok": "✅",
}


def render_validation() -> None:
    """Zeigt die Ergebnisse der Modellprüfung in der Streamlit-Oberfläche an."""
    page_header(
        "Prüfung",
        "Plausibilitätsprüfung des aktuellen Modells.",
        "Qualitätssicherung",
    )

    with st.spinner("Modell wird geprüft ..."):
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

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Fehler", counts["error"])
    c2.metric("Warnungen", counts["warning"])
    c3.metric("Hinweise", counts["info"])
    c4.metric("Status", "Bereit" if counts["error"] == 0 else "Prüfen")

    if counts["error"]:
        st.error(
            "Behebe zuerst die Fehler. Mit **Bearbeiten** kommst du direkt "
            "zur passenden Stelle."
        )
    elif counts["warning"]:
        st.warning(
            "Keine Fehler gefunden. Prüfe noch die Warnungen."
        )
    else:
        st.success("Keine Auffälligkeiten gefunden.")

    tab_findings, tab_all = st.tabs(["Auffälligkeiten", "Alle Prüfungen"])

    with tab_findings:
        filtered = findings.loc[findings["severity"] != "ok"]
        if filtered.empty:
            st.info("Keine Auffälligkeiten vorhanden.")
        else:
            for index, finding in filtered.reset_index(drop=True).iterrows():
                _render_finding(finding, index)

    with tab_all:
        display = findings.copy()
        display["Status"] = display["severity"].map(SEVERITY_LABELS)
        display["Kategorie"] = display["category"]
        display["Baustein"] = display["entity"]
        display["Prüfung"] = display["message"]

        st.dataframe(
            display[["Status", "Kategorie", "Baustein", "Prüfung"]],
            hide_index=True,
            width="stretch",
        )

        with st.expander("Prüfumfang"):
            st.markdown(
                """
- Vollständigkeit von Businessobjekt, Komponenten und Prozessen
- nicht modellierte Prozessschritte und ungenutzte Komponenten
- gültige Wahrscheinlichkeiten, λ/μ und Konsistenz von `P_Av`
- gültige Impact-Werte
- Gewichtssumme gewichteter Z-Blöcke
- aktuelle Zwei-Komponenten-Regel für Redundanzblöcke
- doppelte Verwendung einer Komponente innerhalb desselben Prozesses
- Referenzen zwischen Prozessen, Komponenten und Z-Blöcken
- lückenlose Reihenfolge der Bausteine im Prozess-RBD
                """
            )


def _render_finding(finding, index: int) -> None:
    """Zeigt einen Prüfhinweis in der Streamlit-Oberfläche an."""
    severity = str(finding["severity"])
    category = str(finding["category"])
    entity = str(finding["entity"] or "")
    message = str(finding["message"])

    with st.container(border=True):
        status_col, text_col, action_col = st.columns(
            [0.7, 5.4, 1.2],
            vertical_alignment="center",
        )

        with status_col:
            st.markdown(
                f"**{SEVERITY_ICONS.get(severity, '•')} "
                f"{SEVERITY_LABELS.get(severity, severity)}**"
            )

        with text_col:
            title = category + (f" · {entity}" if entity else "")
            st.markdown(f"**{title}**")
            st.caption(message)

        with action_col:
            target = _finding_target(finding)
            if target is not None:
                if st.button(
                    "Bearbeiten",
                    width="stretch",
                    key=f"edit_finding_{index}",
                ):
                    request_navigation(**target)


def _finding_target(finding) -> dict | None:
    """Ermittelt, zu welchem Modellelement ein Prüfhinweis gehört."""
    category = str(finding["category"])
    entity = str(finding["entity"] or "")
    message = str(finding["message"])

    component_id = _first_id(entity, "K")
    process_id = _first_id(entity, "P")
    usage_id = _first_id(entity, "U")
    block_id = _first_id(entity, "Z")

    if category == "Projekt":
        return {"view": "Übersicht"}

    if category == "Komponenten":
        if component_id:
            return {
                "view": "Komponenten",
                "component_id": component_id,
            }
        return {"view": "Komponenten"}

    if category == "Prozesse":
        if process_id and "modellierten technischen Baustein" in message:
            return {
                "view": "Modellierung",
                "process_id": process_id,
            }
        if process_id:
            return {
                "view": "Prozesse",
                "process_id": process_id,
            }
        return {"view": "Prozesse"}

    if category == "Z-Blöcke" and block_id:
        process = _process_for_block(block_id)
        return {
            "view": "Modellierung",
            "process_id": process,
            "element_type": "block",
            "element_id": block_id,
        }

    if category in {"Impacts", "Referenzen"}:
        if usage_id:
            process = _process_for_usage(usage_id)
            return {
                "view": "Modellierung",
                "process_id": process,
                "element_type": "direct",
                "element_id": usage_id,
            }

        if block_id:
            process = _process_for_block(block_id)
            return {
                "view": "Modellierung",
                "process_id": process,
                "element_type": "block",
                "element_id": block_id,
            }

    if category in {"Modellierung", "RBD-Reihenfolge"}:
        if process_id:
            return {
                "view": "Modellierung",
                "process_id": process_id,
            }

    return None


def _process_for_usage(usage_id: str) -> str | None:
    """Ermittelt den Prozess, zu dem eine direkte Nutzung gehört."""
    rows = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["usage_id"].astype(str) == str(usage_id)
    ]
    if rows.empty:
        return None
    return str(rows.iloc[0]["process_id"])


def _process_for_block(block_id: str) -> str | None:
    """Ermittelt den Prozess, zu dem ein Zwischenblock gehört."""
    rows = st.session_state.blocks.loc[
        st.session_state.blocks["block_id"].astype(str) == str(block_id)
    ]
    if rows.empty:
        return None
    return str(rows.iloc[0]["process_id"])


def _first_id(text: str, prefix: str) -> str | None:
    """Liefert die erste gültige ID aus einer Liste von Kandidaten."""
    match = re.search(rf"\b{re.escape(prefix)}\d+\b", text)
    return match.group(0) if match else None
