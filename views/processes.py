"""Stellt die Erfassung, Reihenfolge und Bearbeitung der Prozessschritte bereit.

Autor: Udo Schmidt
"""

from __future__ import annotations

import streamlit as st

from core.notifications import queue_toast
from core.navigation import request_navigation

from core.state import (
    add_process,
    delete_process,
    move_process,
    next_id,
    update_process,
)
from core.validators import require_text, require_unique_name


def render_processes() -> None:
    """Zeigt die Prozesse in der Streamlit-Oberfläche an."""
    from core.ui import page_header

    page_header(
        "Prozesse",
        "Prozessschritte und ihre Reihenfolge.",
        "Stammdaten",
    )

    # Kein zusätzlicher Reiter mehr:
    # Übersicht ist Standard, + und Bearbeiten öffnen direkt den Inhalt.
    mode = str(st.session_state.get("process_page_mode", "Übersicht"))

    if mode == "Neu anlegen":
        _process_create_form()
    elif mode == "Bearbeiten":
        _process_edit_section()
    else:
        st.session_state["process_page_mode"] = "Übersicht"
        _process_table()


def _process_create_form() -> None:
    """Zeigt das Formular zum Anlegen eines neuen Prozessschritts an."""
    back_col, title_col = st.columns([1.1, 5.9], vertical_alignment="center")
    with back_col:
        if st.button(
            "← Zurück",
            width="stretch",
            key="back_from_process_create",
        ):
            request_navigation(
                "Prozesse",
                page_mode="Übersicht",
            )

    with title_col:
        st.markdown("#### Neuer Prozessschritt")

    with st.form("add_process_form", clear_on_submit=True):
        name = st.text_input(
            "Prozessschritt",
            placeholder="z. B. Meldung sichten und SOC-Ticket erstellen",
        )
        description = st.text_area(
            "Beschreibung",
            placeholder="Optional: kurze fachliche Beschreibung des Prozessschritts",
        )

        submitted = st.form_submit_button(
            "Prozessschritt hinzufügen",
            type="primary",
            width="stretch",
        )

    if not submitted:
        return

    try:
        clean_name = require_text(name, "Prozessschritt")
        require_unique_name(
            st.session_state.processes,
            clean_name,
            column="name",
            entity_name="Prozessschritt",
        )

        process_id = next_id(
            st.session_state.processes,
            column="process_id",
            prefix="P",
        )
        add_process(
            {
                "process_id": process_id,
                "name": clean_name,
                "description": description.strip(),
                "sort_order": len(st.session_state.processes) + 1,
            }
        )
        queue_toast(f"{process_id} – {clean_name} wurde angelegt.", icon="✅")
        st.session_state["process_page_mode"] = "Übersicht"
        st.rerun()
    except ValueError as exc:
        st.error(str(exc))


def _process_edit_section() -> None:
    """Zeigt den Bereich zum Bearbeiten eines bestehenden Prozessschritts an."""
    back_col, title_col = st.columns([1.1, 5.9], vertical_alignment="center")
    with back_col:
        if st.button(
            "← Zurück",
            width="stretch",
            key="back_from_process_edit",
        ):
            request_navigation(
                "Prozesse",
                page_mode="Übersicht",
            )

    with title_col:
        st.markdown("#### Prozessschritt bearbeiten")

    processes = st.session_state.processes.sort_values("sort_order")
    if processes.empty:
        st.info("Noch keine Prozessschritte zum Bearbeiten vorhanden.")
        return

    options = {
        f"{row.process_id} – {row.name}": str(row.process_id)
        for row in processes.itertuples()
    }

    requested_process_id = st.session_state.pop("process_edit_request", None)
    if requested_process_id:
        requested_label = next(
            (
                label
                for label, value in options.items()
                if value == str(requested_process_id)
            ),
            None,
        )
        if requested_label:
            st.session_state["edit_process_selection"] = requested_label

    selected_label = st.selectbox(
        "Prozessschritt auswählen",
        options=list(options),
        key="edit_process_selection",
    )
    process_id = options[selected_label]
    process = processes.loc[
        processes["process_id"].astype(str) == process_id
    ].iloc[0]

    with st.form(f"edit_process_form_{process_id}"):
        name = st.text_input("Prozessschritt", value=str(process["name"]))
        description = st.text_area(
            "Beschreibung",
            value=str(process["description"]),
        )
        position = st.number_input(
            "Position im Prozessablauf",
            min_value=1,
            max_value=len(processes),
            value=int(process["sort_order"]),
            step=1,
        )

        submitted = st.form_submit_button(
            "Änderungen speichern",
            type="primary",
            width="stretch",
        )

    if submitted:
        try:
            clean_name = require_text(name, "Prozessschritt")
            require_unique_name(
                st.session_state.processes,
                clean_name,
                column="name",
                entity_name="Prozessschritt",
                exclude_column="process_id",
                exclude_value=process_id,
            )
            update_process(
                process_id,
                name=clean_name,
                description=description.strip(),
                target_position=int(position),
            )
            queue_toast(f"{process_id} wurde aktualisiert.", icon="✅")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    st.markdown("#### Schnell verschieben")
    left, right = st.columns(2)
    with left:
        if st.button(
            "← Eine Position nach oben",
            width="stretch",
            disabled=int(process["sort_order"]) <= 1,
            key=f"move_process_up_{process_id}",
        ):
            move_process(process_id, -1)
            st.rerun()
    with right:
        if st.button(
            "Eine Position nach unten →",
            width="stretch",
            disabled=int(process["sort_order"]) >= len(processes),
            key=f"move_process_down_{process_id}",
        ):
            move_process(process_id, 1)
            st.rerun()

    st.divider()
    _process_delete_section(process_id, str(process["name"]))


def _process_table() -> None:
    """Zeigt die vorhandenen Prozessschritte als Tabelle an."""
    processes = st.session_state.processes.sort_values("sort_order")

    if processes.empty:
        with st.container(border=True):
            st.markdown("#### Noch keine Prozessschritte")
            st.write(
                "Hier legst du die Prozessschritte an. Lege den ersten "
                "Prozessschritt an."
            )
            if st.button(
                "＋ Ersten Prozess anlegen",
                type="primary",
                width="stretch",
                key="empty_process_create",
            ):
                request_navigation(
                    "Prozesse",
                    page_mode="Neu anlegen",
                )
        return

    action_col, search_col = st.columns([1.2, 4.8], vertical_alignment="bottom")
    with action_col:
        if st.button(
            "＋ Prozess",
            type="primary",
            width="stretch",
            key="quick_add_process",
        ):
            request_navigation(
                "Prozesse",
                page_mode="Neu anlegen",
            )

    with search_col:
        query = st.text_input(
            "Prozesse durchsuchen",
            placeholder="Name, Beschreibung oder ID",
            key="process_search",
        ).strip().lower()

    filtered = processes.loc[
        processes.apply(
            lambda row: (
                not query
                or query in str(row["process_id"]).lower()
                or query in str(row["name"]).lower()
                or query in str(row["description"]).lower()
            ),
            axis=1,
        )
    ]

    st.caption(
        f"{len(filtered)} von {len(processes)} Prozessschritten"
        if query
        else f"{len(processes)} Prozessschritte"
    )

    if filtered.empty:
        st.info("Kein Prozessschritt entspricht der Suche.")
        return

    for _, row in filtered.iterrows():
        process_id = str(row["process_id"])
        process_name = str(row["name"])
        description = str(row["description"] or "").strip()

        with st.container(border=True):
            title_col, action_col = st.columns([5.5, 1], vertical_alignment="center")

            with title_col:
                st.markdown(
                    f"**{int(row['sort_order'])}. · {process_id} · {process_name}**"
                )
                if description:
                    st.caption(description)

            with action_col:
                if st.button(
                    "Bearbeiten",
                    width="stretch",
                    key=f"edit_process_from_list_{process_id}",
                ):
                    request_navigation(
                        "Prozesse",
                        process_id=process_id,
                    )

    chain = " → ".join(
        ["Start", *processes["process_id"].astype(str).tolist(), "Ende"]
    )
    with st.expander("Prozesskette"):
        st.info(chain)

def _process_delete_section(process_id: str, process_name: str) -> None:
    """Zeigt den Bereich zum Löschen eines Prozessschritts an."""
    st.markdown("#### Prozessschritt löschen")
    st.caption(
        "Dabei werden auch die zugehörigen Verknüpfungen und Z-Blöcke "
        "dieses Prozessschritts entfernt."
    )

    if st.button(
        "Prozessschritt löschen",
        width="stretch",
        key=f"delete_process_{process_id}",
    ):
        _delete_process_dialog(process_id, process_name)


@st.dialog("Prozessschritt löschen?")
def _delete_process_dialog(process_id: str, process_name: str) -> None:
    """Zeigt den Bestätigungsdialog zum Löschen eines Prozessschritts an."""
    st.write(f"**{process_id} · {process_name}** wirklich löschen?")
    st.warning(
        "Alle Modellierungsdaten dieses Prozessschritts "
        "werden ebenfalls entfernt."
    )

    cancel_col, delete_col = st.columns(2)

    with cancel_col:
        if st.button(
            "Abbrechen",
            width="stretch",
            key=f"cancel_process_delete_{process_id}",
        ):
            st.rerun()

    with delete_col:
        if st.button(
            "Endgültig löschen",
            type="primary",
            width="stretch",
            key=f"confirm_process_delete_{process_id}",
        ):
            delete_process(process_id)
            queue_toast(
                f"{process_id} – {process_name} wurde gelöscht.",
                icon="🗑️",
            )
            st.session_state["process_page_mode"] = "Übersicht"
            st.rerun()
