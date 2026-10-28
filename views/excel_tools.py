"""Stellt Excel-Import, Projekt-Download und die zugehörige Anleitung in der Übersicht bereit.

Autor: Udo Schmidt
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from core.excel_export import export_project_excel
from core.excel_import import ExcelImportPlan, prepare_excel_import
from core.notifications import queue_toast
from core.persistence import autosave_current_session, has_open_project
from core.project_io import (
    apply_project_to_session_state,
    project_from_session_state,
    safe_project_filename,
)


def render_excel_tools() -> None:
    """Excel-Import und Anleitung für das aktuell geöffnete Projekt."""
    current_excel_data: bytes | None = None
    current_excel_error: str | None = None
    if has_open_project():
        try:
            current_excel_data = export_project_excel(project_from_session_state())
        except Exception as exc:
            current_excel_error = str(exc)

    tab_import, tab_guide = st.tabs(["Excel-Import", "Anleitung"])

    with tab_import:
        _render_excel_import(current_excel_data, current_excel_error)

    with tab_guide:
        _render_excel_guide()


def _render_excel_guide() -> None:
    """Zeigt die Anleitung für den Excel-Import in der Streamlit-Oberfläche an."""
    st.markdown(
        r"""
Grundprinzip

- Grüne Felder sind Eingabefelder und werden vom Benutzer gepflegt.
- Sobald eine Zeile verwendet wird, müssen alle grünen Felder dieser Zeile einen Wert enthalten.
- Weiße Felder werden vom Tool vergeben oder berechnet.

Excel-Import

1. Lade im Reiter Excel-Import entweder die leere Excel-Vorlage oder direkt das aktuelle Projekt als Excel-Datei herunter.
2. Befülle bzw. ändere die grünen Felder in den Blättern Übersicht, Komponenten, Prozesse und Modellierung. Der Name des Businessobjekts in Übersicht darf leer bleiben; dann wird der Name des geöffneten Projekts beibehalten.
3. Lade die Datei im Reiter Excel-Import hoch.
4. Prüfe die Importvorschau. Keine Änderung bedeutet, dass der vorhandene Wert identisch ist. Aktualisieren kennzeichnet geänderte Werte; die betroffenen Werte werden fett dargestellt. Neu kennzeichnet neu anzulegende Einträge.
5. Fehlerhafte Eingabefelder werden in der Vorschau rot hinterlegt.

Wichtige Regeln für die Eingabe

- Komponenten und Prozesse werden über ihren Namen erkannt. Groß-/Kleinschreibung wird dabei ignoriert. Ein umbenannter bestehender Eintrag wird deshalb als neuer Eintrag interpretiert.
- In Komponenten werden \(\lambda\) und \(\mu\) in 1/h angegeben. Confidentiality, Integrity und Authenticity werden als Prozentwerte zwischen 0 und 100 eingetragen.
- In Prozesse muss die Position im Prozessablauf eine eindeutige positive ganze Zahl sein.
- In Modellierung sind die Bausteintypen `direkt`, `gewichtet` und `redundant` zulässig.
- Gewichtete Blöcke benötigen mindestens zwei Komponenten. Die Gewichte können z. B. als 40 und 60 oder als 0,4 und 0,6 angegeben werden und müssen zusammen 100 % bzw. 1,0 ergeben.
- Redundanzblöcke bestehen in der aktuellen Version aus genau zwei Komponenten.
- Eine Komponente darf innerhalb desselben Prozessschritts nur einmal verwendet werden.
- Einträge, die in der Excel-Datei fehlen, bleiben im Projekt erhalten. Löschen ist über den Excel-Import nicht möglich.
- Technische Zerlegungen werden nicht über Excel übertragen. Für eine vollständige Sicherung einschließlich technischer Detailebenen ist der JSON-Projektexport zu verwenden.
        """
    )


# Download und Upload liegen bewusst zusammen, damit die Datei direkt bearbeitet und wieder importiert werden kann.
def _render_excel_import(
    current_excel_data: bytes | None,
    current_excel_error: str | None,
) -> None:
    """Zeigt den Excel-Import in der Streamlit-Oberfläche an."""
    if not has_open_project():
        st.info(
            "Der Excel-Import ergänzt ein bereits geöffnetes Projekt. "
            "Öffne oder erstelle zuerst ein Projekt."
        )
        return

    template_path = Path(__file__).resolve().parents[1] / "assets" / "Excel_Importvorlage.xlsx"
    col_template, col_current = st.columns(2)

    with col_template:
        if template_path.exists():
            st.download_button(
                "Excel-Vorlage herunterladen",
                data=template_path.read_bytes(),
                file_name="Excel_Importvorlage_RBD.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
                key="download_excel_import_template",
            )
        else:
            st.warning("Die Excel-Importvorlage wurde nicht gefunden.")

    with col_current:
        if current_excel_error is not None:
            st.error(
                "Aktuelles Projekt konnte nicht als Excel vorbereitet werden: "
                f"{current_excel_error}"
            )
        elif current_excel_data is None:
            st.error("Aktuelles Projekt konnte nicht als Excel vorbereitet werden.")
        else:
            st.download_button(
                "Aktuelles Projekt als Excel herunterladen",
                data=current_excel_data,
                file_name=safe_project_filename(
                    st.session_state.business_name,
                    "xlsx",
                ),
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
                key="download_current_project_excel_import_tab",
            )

    st.caption(
        "Hinweis: Technische Zerlegungen werden nicht über Excel übertragen. "
        "Für eine vollständige Sicherung des Projekts einschließlich technischer "
        "Detailebenen ist der JSON-Projektexport zu verwenden."
    )
    st.caption(
        "Nutze entweder die leere Vorlage oder lade das aktuelle Projekt mit bereits "
        "gefüllten IDs und Werten herunter, bearbeite die grünen Felder und importiere "
        "die Datei anschließend wieder."
    )

    upload_key = f"excel_project_import_file_{st.session_state.get('_excel_import_upload_version', 0)}"
    uploaded_file = st.file_uploader(
        "Eine Excel-Datei auswählen",
        type=["xlsx"],
        accept_multiple_files=False,
        key=upload_key,
        help=(
            "Es kann genau eine .xlsx-Datei importiert werden. Erwartet werden die "
            "Blätter Übersicht, Komponenten, Prozesse und Modellierung."
        ),
    )

    if uploaded_file is None:
        return

    # Streamlit liefert bei accept_multiple_files=False regulär genau ein
    # UploadedFile-Objekt. Die zusätzliche Prüfung hält den Import auch dann
    # strikt auf eine Datei begrenzt, falls ein Client dennoch mehrere Dateien
    # übermittelt.
    if isinstance(uploaded_file, (list, tuple)):
        if len(uploaded_file) != 1:
            st.error("Bitte genau eine Excel-Datei hochladen. Mehrfachauswahl ist nicht zulässig.")
            return
        uploaded_file = uploaded_file[0]

    current_name = str(st.session_state.business_name or "").strip()
    default_update_name = not bool(current_name)
    update_business_name = st.checkbox(
        "Name des Businessobjekts aus Excel übernehmen",
        value=default_update_name,
        key="excel_import_update_business_name",
        help=(
            "Ist die Option deaktiviert, bleibt der Name des aktuell geöffneten Projekts erhalten. "
            "Ist das Namensfeld in Excel leer, bleibt der aktuelle Projektname unabhängig von dieser Option erhalten."
        ),
    )

    try:
        with st.spinner("Excel-Datei wird geprüft und Importvorschau erstellt ..."):
            plan = prepare_excel_import(
                uploaded_file.getvalue(),
                project_from_session_state(),
                update_business_name=bool(update_business_name),
            )
    except Exception as exc:
        st.error(f"Excel-Import konnte nicht vorbereitet werden: {exc}")
        return

    _render_excel_import_validation(plan)
    _render_excel_import_preview(plan)

    if not plan.is_valid:
        st.error("Der Import ist wegen der oben aufgeführten Fehler gesperrt.")
        return

    st.info(
        "Der Excel-Import ergänzt oder aktualisiert das Projekt. Nicht in Excel "
        "enthaltene Projektdaten werden nicht gelöscht."
    )

    if st.button(
        "Excel-Daten importieren",
        type="primary",
        width="stretch",
        key="apply_excel_project_import",
    ):
        st.session_state["_pending_excel_import_project"] = plan.merged_project
        st.session_state["_pending_excel_import_summary"] = plan.summary
        _excel_import_confirm_dialog()


# Vor dem Import werden Fehler und Änderungen in einer Vorschau dargestellt.
def _render_excel_import_validation(plan: ExcelImportPlan) -> None:
    """Zeigt das Prüfergebnis des Excel-Imports in der Streamlit-Oberfläche an."""
    error_count = len(plan.errors)
    warning_count = len(plan.warnings)

    st.markdown("#### Prüfung")
    if error_count == 0 and warning_count == 0:
        st.success("Excel-Datei geprüft – keine Fehler oder Warnungen gefunden.")
    elif error_count == 0:
        st.success("Excel-Datei geprüft – keine blockierenden Fehler gefunden.")

    for issue in plan.errors:
        st.error(issue.label)
    for issue in plan.warnings:
        st.warning(issue.label)


def _render_excel_import_preview(plan: ExcelImportPlan) -> None:
    """Zeigt die Vorschau des Excel-Imports in der Streamlit-Oberfläche an."""
    st.markdown("#### Importvorschau")

    if plan.summary:
        c1, c2, c3, c4 = st.columns(4)
        component_total = (
            plan.summary.get("components_new", 0)
            + plan.summary.get("components_updated", 0)
            + plan.summary.get("components_unchanged", 0)
        )
        process_total = (
            plan.summary.get("processes_new", 0)
            + plan.summary.get("processes_updated", 0)
            + plan.summary.get("processes_unchanged", 0)
        )
        modeling_total = (
            plan.summary.get("modeling_new", 0)
            + plan.summary.get("modeling_updated", 0)
            + plan.summary.get("modeling_unchanged", 0)
        )
        c1.metric(
            "Komponenten",
            component_total,
            (
                f"{plan.summary.get('components_new', 0)} neu · "
                f"{plan.summary.get('components_updated', 0)} geändert · "
                f"{plan.summary.get('components_unchanged', 0)} unverändert"
            ),
            delta_color="off",
        )
        c2.metric(
            "Prozesse",
            process_total,
            (
                f"{plan.summary.get('processes_new', 0)} neu · "
                f"{plan.summary.get('processes_updated', 0)} geändert · "
                f"{plan.summary.get('processes_unchanged', 0)} unverändert"
            ),
            delta_color="off",
        )
        c3.metric(
            "Modellierung",
            modeling_total,
            (
                f"{plan.summary.get('modeling_new', 0)} neu · "
                f"{plan.summary.get('modeling_updated', 0)} geändert · "
                f"{plan.summary.get('modeling_unchanged', 0)} unverändert"
            ),
            delta_color="off",
        )
        c4.metric("Z-Blöcke", plan.summary.get("blocks", 0))
        st.caption(
            f"Modellierte Prozesse in der Excel-Datei: {plan.summary.get('modeled_processes', 0)}"
        )

    st.caption(f"Businessobjekt in Excel: {plan.business_name or '—'}")

    with st.expander("Komponenten", expanded=not plan.components_preview.empty):
        if plan.components_preview.empty:
            st.caption("Keine Komponenten enthalten.")
        else:
            _render_preview_legend(plan.components_preview)
            st.dataframe(
                _style_import_preview(plan.components_preview),
                hide_index=True,
                width="stretch",
            )

    with st.expander("Prozesse"):
        if plan.processes_preview.empty:
            st.caption("Keine Prozessschritte enthalten.")
        else:
            _render_preview_legend(plan.processes_preview)
            st.dataframe(
                _style_import_preview(plan.processes_preview),
                hide_index=True,
                width="stretch",
            )

    with st.expander("Modellierung"):
        if plan.modeling_preview.empty:
            st.caption("Keine Modellierungszeilen enthalten.")
        else:
            _render_preview_legend(
                plan.modeling_preview,
                extra="Nicht in Excel enthaltene Modellierungsbausteine bleiben unverändert im Projekt.",
            )
            st.dataframe(
                _style_import_preview(plan.modeling_preview),
                hide_index=True,
                width="stretch",
            )


def _render_preview_legend(dataframe: pd.DataFrame, *, extra: str = "") -> None:
    """Zeigt die Legende der Importvorschau in der Streamlit-Oberfläche an."""
    parts = []
    if dataframe.attrs.get("invalid_cells"):
        parts.append("Rot hinterlegte Felder enthalten einen blockierenden Fehler und müssen korrigiert werden.")
    if dataframe.attrs.get("changed_cells"):
        parts.append("Fett dargestellte Werte unterscheiden sich vom aktuell gespeicherten Wert.")
    if extra:
        parts.append(extra)
    if parts:
        st.caption(" ".join(parts))


def _style_import_preview(dataframe: pd.DataFrame):
    """Markiert geänderte Werte fett und blockierende Eingabefehler rot."""
    styler = dataframe.style
    changed_cells = dataframe.attrs.get("changed_cells", {})
    for row_position, columns in changed_cells.items():
        if not isinstance(row_position, int) or row_position >= len(dataframe.index):
            continue
        row_label = dataframe.index[row_position]
        for column in columns:
            if column not in dataframe.columns:
                continue
            styler = styler.set_properties(
                subset=pd.IndexSlice[[row_label], [column]],
                **{"font-weight": "700"},
            )

    invalid_cells = dataframe.attrs.get("invalid_cells", {})
    for row_position, columns in invalid_cells.items():
        if not isinstance(row_position, int) or row_position >= len(dataframe.index):
            continue
        row_label = dataframe.index[row_position]
        for column in columns:
            if column not in dataframe.columns:
                continue
            styler = styler.set_properties(
                subset=pd.IndexSlice[[row_label], [column]],
                **{
                    "background-color": "#ffd6d6",
                    "color": "#7f1d1d",
                    "font-weight": "700",
                    "border": "1px solid #dc2626",
                },
            )
    return styler


@st.dialog("Excel-Daten importieren?")
def _excel_import_confirm_dialog() -> None:
    """Zeigt den Bestätigungsdialog zum Anwenden eines geprüften Excel-Imports an."""
    summary = st.session_state.get("_pending_excel_import_summary", {})
    st.write(
        "Die geprüften Excel-Daten werden jetzt in das aktuell geöffnete Projekt übernommen. "
        "Dabei werden keine bestehenden Einträge gelöscht."
    )
    if summary:
        st.caption(
            f"{summary.get('components_new', 0)} neue Komponenten · "
            f"{summary.get('components_updated', 0)} geänderte Komponenten · "
            f"{summary.get('components_unchanged', 0)} unveränderte Komponenten · "
            f"{summary.get('processes_new', 0)} neue Prozesse · "
            f"{summary.get('processes_updated', 0)} geänderte Prozesse · "
            f"{summary.get('processes_unchanged', 0)} unveränderte Prozesse · "
            f"{summary.get('modeling_new', 0)} neue Modellierungszeilen · "
            f"{summary.get('modeling_updated', 0)} geänderte Modellierungszeilen · "
            f"{summary.get('modeling_unchanged', 0)} unveränderte Modellierungszeilen · "
            f"{summary.get('blocks', 0)} Z-Blöcke"
        )

    cancel_col, import_col = st.columns(2)
    with cancel_col:
        if st.button("Abbrechen", width="stretch", key="cancel_excel_import"):
            st.session_state.pop("_pending_excel_import_project", None)
            st.session_state.pop("_pending_excel_import_summary", None)
            st.rerun()

    with import_col:
        if st.button(
            "Importieren",
            type="primary",
            width="stretch",
            key="confirm_excel_import",
        ):
            project = st.session_state.pop("_pending_excel_import_project", None)
            st.session_state.pop("_pending_excel_import_summary", None)
            if isinstance(project, dict):
                with st.spinner("Excel-Daten werden übernommen ..."):
                    apply_project_to_session_state(project)
                    autosave_current_session()
                st.session_state["_excel_import_upload_version"] = (
                    int(st.session_state.get("_excel_import_upload_version", 0)) + 1
                )
                queue_toast("Excel-Daten wurden importiert.", icon="📊")
            st.rerun()
