"""Stellt den Modellierungsarbeitsbereich für direkte Abhängigkeiten, gewichtete Blöcke und Redundanzen bereit.

Autor: Udo Schmidt
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.notifications import queue_toast
from core.navigation import request_navigation
from core.rbd_web import process_model_preview_html

from core.engine import calculate_block, calculate_direct_usage
from core.state import (
    add_block,
    add_direct_usage,
    delete_block,
    delete_direct_usage,
    get_model_sequence,
    move_model_element,
    next_id,
    update_block,
    update_direct_usage,
)
from core.validators import (
    require_impacts,
    require_text,
    require_unique_name,
    require_weight_sum,
)


GOAL_LABELS = {
    "A": "Av – Availability",
    "C": "Conf – Confidentiality",
    "I": "Int – Integrity",
    "Au": "Au – Authenticity",
}


# Hauptansicht: Prozess auswählen, Struktur anzeigen und Bausteine bearbeiten.
def render_modeling() -> None:
    """Zeigt die Modellierung in der Streamlit-Oberfläche an."""
    from core.ui import page_header

    page_header(
        "Modellierung",
        "Technischen Aufbau eines Prozessschritts modellieren.",
        "Modell",
    )

    if st.session_state.components.empty:
        st.warning("Lege zuerst mindestens eine Komponente an.")
        return

    if st.session_state.processes.empty:
        st.warning("Lege zuerst mindestens einen Prozessschritt an.")
        return

    process_rows = st.session_state.processes.sort_values("sort_order").reset_index(drop=True)
    process_options = {
        f"{row.process_id} – {row.name}": str(row.process_id)
        for row in process_rows.itertuples()
    }

    requested_process_id = st.session_state.pop(
        "modeling_requested_process_id",
        None,
    )
    selector_key = "modeling_process_selector"

    if requested_process_id:
        for label, option_process_id in process_options.items():
            if option_process_id == str(requested_process_id):
                st.session_state[selector_key] = label
                break

    with st.container(border=True):
        selected_label = st.selectbox(
            "Aktiver Prozessschritt",
            options=list(process_options),
            help="Alle Änderungen beziehen sich auf diesen Prozess.",
            key=selector_key,
        )
        process_id = process_options[selected_label]
        process_row = process_rows.loc[
            process_rows["process_id"].astype(str) == process_id
        ].iloc[0]

        description = str(process_row.get("description", "") or "").strip()
        if description:
            st.caption(description)

        sequence = get_model_sequence(process_id)
        direct_count = int(
            (
                st.session_state.direct_usages["process_id"].astype(str)
                == process_id
            ).sum()
        )
        block_count = int(
            (
                st.session_state.blocks["process_id"].astype(str)
                == process_id
            ).sum()
        )

        used_components = set(
            st.session_state.direct_usages.loc[
                st.session_state.direct_usages["process_id"].astype(str) == process_id,
                "component_id",
            ].astype(str)
        )
        used_components.update(
            st.session_state.block_members.loc[
                st.session_state.block_members["process_id"].astype(str) == process_id,
                "component_id",
            ].astype(str)
        )

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Bausteine", len(sequence))
        c2.metric("Direkt", direct_count)
        c3.metric("Z-Blöcke", block_count)
        c4.metric("Freie Komponenten", len(_available_component_ids(process_id)))

    _render_process_preview(
        process_id=process_id,
        process_name=str(process_row["name"]),
    )

    focus = st.session_state.get("modeling_focus") or {}
    requested_mode = st.session_state.pop("modeling_requested_mode", None)
    mode_key = f"modeling_workspace_mode_{process_id}"

    if requested_mode:
        st.session_state[mode_key] = requested_mode
    elif focus:
        st.session_state[mode_key] = "Baustein bearbeiten"
    elif mode_key not in st.session_state:
        st.session_state[mode_key] = (
            "Baustein hinzufügen" if sequence.empty else "Struktur"
        )

    # Keine zusätzliche Arbeitsbereich-Navigation mehr:
    # Struktur ist die normale Ansicht. + Baustein und Bearbeiten öffnen
    # direkt den passenden Inhalt.
    mode = str(st.session_state.get(mode_key, "Struktur"))

    if mode == "Baustein bearbeiten":
        _render_selected_element_editor(process_id, sequence)
    elif mode == "Baustein hinzufügen":
        _render_add_editor(process_id)
    else:
        st.session_state[mode_key] = "Struktur"
        _render_structure_workspace(process_id, sequence)

    # Deep-Link-Fokus nur für den ersten gezielten Sprung verwenden.
    st.session_state.pop("modeling_focus", None)


def _render_process_preview(*, process_id: str, process_name: str) -> None:
    """Zeigt die Vorschau der Prozesse in der Streamlit-Oberfläche an."""
    header_col, hint_col = st.columns([3.2, 1], vertical_alignment="bottom")

    with header_col:
        st.markdown("#### Live-RBD-Vorschau")
        st.caption(f"{process_id} · {process_name}")

    with hint_col:
        st.caption("Bei Bedarf horizontal scrollen")

    with st.container(border=True):
        st.html(
            process_model_preview_html(
                process_id=process_id,
                components=st.session_state.components,
                direct_usages=st.session_state.direct_usages,
                blocks=st.session_state.blocks,
                block_members=st.session_state.block_members,
            ),
            width="stretch",
        )


def _render_structure_workspace(
    process_id: str,
    sequence: pd.DataFrame,
) -> None:
    """Zeigt die Modellierungsstruktur des ausgewählten Prozesses an."""
    title_col, add_col = st.columns([4.8, 1.2], vertical_alignment="center")

    with title_col:
        st.markdown("**Reihenfolge im Prozess-RBD**")
        st.caption(
            "Verschiebe Bausteine mit den Pfeilen. Die Reihenfolge bestimmt "
            "die Darstellung im RBD."
        )

    with add_col:
        if st.button(
            "＋ Baustein",
            type="primary",
            width="stretch",
            key=f"structure_add_{process_id}",
        ):
            request_navigation(
                "Modellierung",
                process_id=process_id,
                modeling_mode="Baustein hinzufügen",
            )

    if sequence.empty:
        with st.container(border=True):
            st.markdown("#### Der Prozess ist technisch noch leer")
            st.write(
                "Füge eine Komponente oder einen Z-Block hinzu."
                ""
            )
            if st.button(
                "Ersten Baustein hinzufügen",
                type="primary",
                width="stretch",
                key=f"empty_model_add_{process_id}",
            ):
                request_navigation(
                    "Modellierung",
                    process_id=process_id,
                    modeling_mode="Baustein hinzufügen",
                )
        return

    for index, entry in sequence.reset_index(drop=True).iterrows():
        _render_sequence_card(
            process_id=process_id,
            sequence=sequence,
            index=index,
            entry=entry,
        )


def _render_sequence_card(
    *,
    process_id: str,
    sequence: pd.DataFrame,
    index: int,
    entry: pd.Series,
) -> None:
    """Zeigt ein Modellierungselement als Karte innerhalb der Prozessreihenfolge an."""
    element_type = str(entry["element_type"])
    element_id = str(entry["element_id"])
    label = _sequence_label(element_type, element_id)

    if element_type == "direct":
        type_label = "Direkt"
        meta = element_id
    else:
        rows = st.session_state.blocks.loc[
            st.session_state.blocks["block_id"].astype(str) == element_id
        ]
        if rows.empty:
            type_label = "Z-Block"
            meta = element_id
        else:
            block = rows.iloc[0]
            type_label = (
                "Gewichteter Z-Block"
                if str(block["block_type"]) == "weighted"
                else "Redundanzblock"
            )
            member_count = int(
                (
                    st.session_state.block_members["block_id"].astype(str)
                    == element_id
                ).sum()
            )
            meta = f"{element_id} · {member_count} Komponenten"

    with st.container(border=True):
        pos_col, text_col, edit_col, up_col, down_col = st.columns(
            [0.55, 4.3, 1.05, 0.55, 0.55],
            vertical_alignment="center",
        )

        with pos_col:
            st.markdown(f"### {index + 1}")

        with text_col:
            st.markdown(f"**{label}**")
            st.caption(f"{type_label} · {meta}")

        with edit_col:
            if st.button(
                "Bearbeiten",
                width="stretch",
                key=f"structure_edit_{process_id}_{element_type}_{element_id}",
            ):
                request_navigation(
                    "Modellierung",
                    process_id=process_id,
                    element_type=element_type,
                    element_id=element_id,
                    modeling_mode="Baustein bearbeiten",
                )

        with up_col:
            if st.button(
                "←",
                key=f"move_up_{process_id}_{element_type}_{element_id}",
                disabled=index == 0,
                help="Im RBD nach links verschieben",
            ):
                move_model_element(
                    process_id,
                    element_type,
                    element_id,
                    -1,
                )
                st.rerun()

        with down_col:
            if st.button(
                "→",
                key=f"move_down_{process_id}_{element_type}_{element_id}",
                disabled=index == len(sequence) - 1,
                help="Im RBD nach rechts verschieben",
            ):
                move_model_element(
                    process_id,
                    element_type,
                    element_id,
                    1,
                )
                st.rerun()


# Abhängig vom gewählten Element wird der passende Editor eingeblendet.
def _render_selected_element_editor(
    process_id: str,
    sequence: pd.DataFrame,
) -> None:
    """Zeigt den passenden Editor für das ausgewählte Modellierungselement an."""
    back_col, title_col = st.columns([1.1, 5.9], vertical_alignment="center")

    with back_col:
        if st.button(
            "← Zurück",
            width="stretch",
            key=f"back_from_model_edit_{process_id}",
        ):
            request_navigation(
                "Modellierung",
                process_id=process_id,
                modeling_mode="Struktur",
            )

    with title_col:
        st.markdown("#### Baustein bearbeiten")

    if sequence.empty:
        st.info(
            "Für diesen Prozess gibt es noch keinen Baustein zum Bearbeiten."
        )
        if st.button(
            "Baustein hinzufügen",
            type="primary",
            width="stretch",
            key=f"edit_empty_add_{process_id}",
        ):
            request_navigation(
                "Modellierung",
                process_id=process_id,
                modeling_mode="Baustein hinzufügen",
            )
        return

    options: dict[str, tuple[str, str]] = {}
    for _, entry in sequence.iterrows():
        element_type = str(entry["element_type"])
        element_id = str(entry["element_id"])
        options[_sequence_label(element_type, element_id)] = (
            element_type,
            element_id,
        )

    selector_key = f"modeling_element_selector_{process_id}"
    focus = st.session_state.get("modeling_focus") or {}
    if focus:
        focused = (
            str(focus.get("element_type", "")),
            str(focus.get("element_id", "")),
        )
        focused_label = next(
            (
                label
                for label, value in options.items()
                if value == focused
            ),
            None,
        )
        if focused_label:
            st.session_state[selector_key] = focused_label

    selected_label = st.selectbox(
        "Baustein auswählen",
        options=list(options),
        key=selector_key,
        help="Wähle den Baustein aus, den du bearbeiten möchtest.",
    )
    element_type, element_id = options[selected_label]

    st.caption(
        "Die Vorschau oben zeigt den aktuellen Prozess. "
        ""
    )

    if element_type == "direct":
        rows = st.session_state.direct_usages.loc[
            st.session_state.direct_usages["usage_id"].astype(str) == element_id
        ]
        if not rows.empty:
            _render_direct_usage_editor(rows.iloc[0])
    else:
        rows = st.session_state.blocks.loc[
            st.session_state.blocks["block_id"].astype(str) == element_id
        ]
        if not rows.empty:
            _render_block_editor(rows.iloc[0])

def _sequence_label(element_type: str, element_id: str) -> str:
    """Erzeugt die lesbare Beschriftung eines Modellierungselements."""
    if element_type == "direct":
        usage_rows = st.session_state.direct_usages.loc[
            st.session_state.direct_usages["usage_id"].astype(str) == element_id
        ]
        if usage_rows.empty:
            return element_id
        component = _component_row(str(usage_rows.iloc[0]["component_id"]))
        return f"{component['component_id']} – {component['name']} · direkt"

    block_rows = st.session_state.blocks.loc[
        st.session_state.blocks["block_id"].astype(str) == element_id
    ]
    if block_rows.empty:
        return element_id
    block = block_rows.iloc[0]
    block_type = "gewichteter Anteil" if block["block_type"] == "weighted" else "Redundanz"
    return f"{block['block_id']} – {block['name']} · {block_type}"

def _render_direct_usage_editor(usage: pd.Series) -> None:
    """Zeigt den Editor für eine direkte Komponentennutzung an."""
    process_id = str(usage["process_id"])
    usage_id = str(usage["usage_id"])
    component = _component_row(str(usage["component_id"]))

    with st.container(border=True):
        st.markdown(
            f"### {component['component_id']} · {component['name']}"
        )
        st.caption(f"Direkte Nutzung · {usage_id}")

        with st.expander("Aktuelle Berechnung anzeigen"):
            _render_calculated_usage(usage)

        st.markdown("#### Direkte Nutzung bearbeiten")

        available_ids = _available_component_ids(
            process_id,
            exclude_usage_id=usage_id,
        )
        component_options = _component_options(available_ids)
        current_label = _label_for_component(
            str(usage["component_id"]),
            component_options,
        )

        with st.form(f"edit_direct_usage_{usage_id}"):
            selected_label = st.selectbox(
                "Komponente",
                options=list(component_options),
                index=list(component_options).index(current_label),
            )
            impacts = _impact_inputs(
                prefix=f"edit_usage_{usage_id}",
                defaults=_impact_defaults_from_row(usage),
            )
            submitted = st.form_submit_button(
                "Änderungen speichern",
                type="primary",
                width="stretch",
            )

        if submitted:
            try:
                require_impacts(impacts)
                update_direct_usage(
                    usage_id,
                    {
                        "component_id": component_options[selected_label],
                        **impacts,
                    },
                )
                queue_toast(
                    "Direkte Nutzung wurde aktualisiert.",
                    icon="✅",
                )
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

        st.divider()
        if st.button(
            "Direkte Nutzung entfernen",
            width="stretch",
            key=f"delete_usage_{usage_id}",
        ):
            _delete_direct_usage_dialog(
                process_id,
                usage_id,
                f"{component['component_id']} · {component['name']}",
            )


@st.dialog("Direkte Nutzung entfernen?")
def _delete_direct_usage_dialog(
    process_id: str,
    usage_id: str,
    component_label: str,
) -> None:
    """Zeigt den Bestätigungsdialog zum Löschen einer direkten Nutzung an."""
    st.write(
        f"**{component_label}** aus diesem Prozess entfernen?"
    )
    st.caption(
        "Die Komponente bleibt im Projekt. "
        "Nur die Nutzung in diesem Prozess wird entfernt."
    )

    cancel_col, delete_col = st.columns(2)
    with cancel_col:
        if st.button(
            "Abbrechen",
            width="stretch",
            key=f"cancel_usage_delete_{usage_id}",
        ):
            st.rerun()

    with delete_col:
        if st.button(
            "Entfernen",
            type="primary",
            width="stretch",
            key=f"confirm_usage_delete_{usage_id}",
        ):
            delete_direct_usage(usage_id)
            queue_toast(
                "Direkte Nutzung wurde entfernt.",
                icon="🗑️",
            )
            request_navigation(
                "Modellierung",
                process_id=process_id,
                modeling_mode="Struktur",
            )

def _render_calculated_usage(usage: pd.Series) -> None:
    """Zeigt die berechneten Werte einer direkten Nutzung an."""
    calculated = calculate_direct_usage(usage, st.session_state.components)
    rows = []
    for goal, label in GOAL_LABELS.items():
        values = calculated[goal]
        rows.append(
            {
                "Schutzziel": label,
                "Probability": _format_probability(values["probability"]),
                "Impact": _format_currency(values["impact"]),
                "Risikowert": _format_currency(values["risk"]),
            }
        )

    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _render_block_editor(block: pd.Series) -> None:
    """Zeigt den Editor für einen gewichteten oder redundanten Zwischenblock an."""
    block_id = str(block["block_id"])
    block_type = str(block["block_type"])
    type_label = (
        "Gewichteter Z-Block"
        if block_type == "weighted"
        else "Redundanzblock"
    )
    members = _block_members(block_id)

    with st.container(border=True):
        st.markdown(f"### {block_id} · {block['name']}")
        st.caption(f"{type_label} · {len(members)} Komponenten")

        with st.expander("Aktuelle Blockstruktur und Berechnung anzeigen"):
            _render_block_member_table(members, block_type)
            st.divider()
            _render_calculated_block(block_id)

        st.markdown("#### Z-Block bearbeiten")
        st.caption(
            "Name, Komponenten, Gewichte und Impacts können angepasst werden."
            ""
        )
        _render_block_edit_form(block, members)

        st.divider()
        if st.button(
            "Z-Block entfernen",
            width="stretch",
            key=f"delete_block_{block_id}",
        ):
            _delete_block_dialog(
                str(block["process_id"]),
                block_id,
                str(block["name"]),
            )


@st.dialog("Z-Block entfernen?")
def _delete_block_dialog(
    process_id: str,
    block_id: str,
    block_name: str,
) -> None:
    """Zeigt den Bestätigungsdialog zum Löschen eines Zwischenblocks an."""
    st.write(f"**{block_id} · {block_name}** wirklich entfernen?")
    st.caption(
        "Die Komponenten bleiben im Projekt. "
        "Nur der Z-Block wird entfernt."
    )

    cancel_col, delete_col = st.columns(2)
    with cancel_col:
        if st.button(
            "Abbrechen",
            width="stretch",
            key=f"cancel_block_delete_{block_id}",
        ):
            st.rerun()

    with delete_col:
        if st.button(
            "Entfernen",
            type="primary",
            width="stretch",
            key=f"confirm_block_delete_{block_id}",
        ):
            delete_block(block_id)
            queue_toast(
                f"{block_id} wurde entfernt.",
                icon="🗑️",
            )
            request_navigation(
                "Modellierung",
                process_id=process_id,
                modeling_mode="Struktur",
            )

def _render_block_member_table(members: pd.DataFrame, block_type: str) -> None:
    """Zeigt die Mitglieder eines Zwischenblocks als bearbeitbare Tabelle an."""
    member_display = members[[
        "component_id",
        "name",
        "weight",
        "impact_a",
        "impact_c",
        "impact_i",
        "impact_au",
    ]].rename(
        columns={
            "component_id": "ID",
            "name": "Komponente",
            "weight": "Gewicht",
            "impact_a": "Impact Av",
            "impact_c": "Impact Conf",
            "impact_i": "Impact Int",
            "impact_au": "Impact Au",
        }
    )

    if block_type == "weighted":
        member_display["Gewicht"] = member_display["Gewicht"].map(
            lambda value: f"{float(value) * 100:.2f} %".replace(".", ",")
        )
    else:
        member_display = member_display.drop(columns=["Gewicht"])

    st.markdown("**Eingangskomponenten**")
    st.dataframe(member_display, hide_index=True, width="stretch")


def _render_calculated_block(block_id: str) -> None:
    """Zeigt die aktuell berechneten Werte eines Zwischenblocks an."""
    try:
        calculated = calculate_block(
            block_id,
            st.session_state.components,
            st.session_state.blocks,
            st.session_state.block_members,
        )
    except ValueError as exc:
        st.error(str(exc))
        return

    result_rows = []
    for goal, label in GOAL_LABELS.items():
        values = calculated[goal]
        result_rows.append(
            {
                "Schutzziel": label,
                "Probability": _format_probability(values["probability"]),
                "Impact": _format_currency(values["impact"]),
                "Risikowert": _format_currency(values["risk"]),
            }
        )

    st.markdown("**Berechneter Z-Block**")
    st.dataframe(pd.DataFrame(result_rows), hide_index=True, width="stretch")


def _render_block_edit_form(block: pd.Series, current_members: pd.DataFrame) -> None:
    """Zeigt das Bearbeitungsformular eines Zwischenblocks an."""
    block_id = str(block["block_id"])
    process_id = str(block["process_id"])
    block_type = str(block["block_type"])

    block_name = st.text_input(
        "Name des Z-Blocks",
        value=str(block["name"]),
        key=f"edit_block_name_{block_id}",
    )

    available_ids = _available_component_ids(
        process_id,
        exclude_block_id=block_id,
    )
    component_options = _component_options(available_ids)
    current_ids = current_members["component_id"].astype(str).tolist()
    default_labels = [
        _label_for_component(component_id, component_options)
        for component_id in current_ids
        if component_id in component_options.values()
    ]

    label = "Komponenten des Blocks" if block_type == "weighted" else "Redundante Komponenten"
    selected_labels = st.multiselect(
        label,
        options=list(component_options),
        default=default_labels,
        key=f"edit_block_members_{block_id}",
    )
    selected_ids = [component_options[item] for item in selected_labels]

    required_count_ok = len(selected_ids) >= 2 if block_type == "weighted" else len(selected_ids) == 2
    if not required_count_ok:
        if block_type == "weighted":
            st.warning("Ein gewichteter Block benötigt mindestens zwei Komponenten.")
        else:
            st.warning("Ein Redundanzblock benötigt aktuell genau zwei Komponenten.")
        return

    editor_data = _member_editor_dataframe(
        selected_ids,
        include_weight=block_type == "weighted",
        existing_members=current_members,
    )
    edited = _member_data_editor(
        editor_data,
        include_weight=block_type == "weighted",
        key=f"edit_block_editor_{block_id}_{'_'.join(selected_ids)}",
    )

    if block_type == "weighted":
        _render_weight_status(edited)

    if not st.button(
        "Z-Block speichern",
        type="primary",
        width="stretch",
        key=f"save_edit_block_{block_id}",
    ):
        return

    try:
        clean_name = require_text(block_name, "Name des Z-Blocks")
        require_unique_name(
            st.session_state.blocks,
            clean_name,
            column="name",
            entity_name="Z-Block",
            exclude_column="block_id",
            exclude_value=block_id,
        )

        if block_type == "weighted":
            weights = [float(value) / 100.0 for value in edited["Gewicht [%]"].tolist()]
            require_weight_sum(weights)

        members = _members_from_editor(
            block_id=block_id,
            process_id=process_id,
            edited=edited,
            include_weight=block_type == "weighted",
        )
        update_block(block_id, name=clean_name, members=members)
        queue_toast(f"{block_id} wurde aktualisiert.", icon="✅")
        st.rerun()
    except ValueError as exc:
        st.error(str(exc))


# Neue Modellbausteine werden je nach Typ über getrennte Eingabeformulare angelegt.
def _render_add_editor(process_id: str) -> None:
    """Zeigt die Auswahl zum Hinzufügen eines neuen Modellierungselements an."""
    back_col, title_col = st.columns([1.1, 5.9], vertical_alignment="center")

    with back_col:
        if st.button(
            "← Zurück",
            width="stretch",
            key=f"back_from_model_add_{process_id}",
        ):
            request_navigation(
                "Modellierung",
                process_id=process_id,
                modeling_mode="Struktur",
            )

    with title_col:
        st.markdown("#### Neuen Baustein hinzufügen")

    st.caption(
        "Wähle den Bausteintyp aus. Nach dem Speichern erscheint er "
        "direkt in der Vorschau."
    )

    available_ids = _available_component_ids(process_id)
    if not available_ids:
        st.info("Alle Komponenten sind in diesem Prozessschritt bereits verwendet.")
        return

    editor_type = st.radio(
        "Bausteintyp",
        options=["Direkte Komponente", "Gewichteter Block", "Redundanzblock"],
        horizontal=True,
        key=f"editor_type_{process_id}",
    )

    if editor_type == "Direkte Komponente":
        _render_direct_editor(process_id, available_ids)
    elif editor_type == "Gewichteter Block":
        _render_weighted_editor(process_id, available_ids)
    else:
        _render_redundancy_editor(process_id, available_ids)


def _render_direct_editor(process_id: str, available_ids: list[str]) -> None:
    """Zeigt das Formular zum Anlegen einer direkten Nutzung an."""
    component_options = _component_options(available_ids)

    with st.form(f"direct_form_{process_id}", clear_on_submit=True):
        selected_label = st.selectbox("Komponente", options=list(component_options))
        impacts = _impact_inputs(prefix=f"direct_{process_id}")

        submitted = st.form_submit_button(
            "Direkte Komponente hinzufügen",
            type="primary",
            width="stretch",
        )

    if not submitted:
        return

    try:
        require_impacts(impacts)
        component_id = component_options[selected_label]
        usage_id = next_id(st.session_state.direct_usages, "usage_id", "U")

        add_direct_usage(
            {
                "usage_id": usage_id,
                "process_id": process_id,
                "component_id": component_id,
                **impacts,
            }
        )
        queue_toast(f"{usage_id} wurde zur Modellierung hinzugefügt.", icon="✅")
        request_navigation(
            "Modellierung",
            process_id=process_id,
            modeling_mode="Struktur",
        )
    except ValueError as exc:
        st.error(str(exc))


def _render_weighted_editor(process_id: str, available_ids: list[str]) -> None:
    """Zeigt das Formular zum Anlegen eines gewichteten Zwischenblocks an."""
    block_name = st.text_input(
        "Name des Z-Blocks",
        placeholder="z. B. Meldequellen",
        key=f"weighted_name_{process_id}",
    )

    component_options = _component_options(available_ids)
    selected_labels = st.multiselect(
        "Komponenten des Blocks",
        options=list(component_options),
        key=f"weighted_members_{process_id}",
    )
    selected_ids = [component_options[label] for label in selected_labels]

    if len(selected_ids) < 2:
        st.caption("Wähle mindestens zwei Komponenten aus.")
        return

    editor_data = _member_editor_dataframe(selected_ids, include_weight=True)
    edited = _member_data_editor(
        editor_data,
        include_weight=True,
        key=f"weighted_editor_{process_id}_{'_'.join(selected_ids)}",
    )
    _render_weight_status(edited)

    if not st.button(
        "Gewichteten Block hinzufügen",
        type="primary",
        width="stretch",
        key=f"save_weighted_{process_id}",
    ):
        return

    try:
        clean_name = require_text(block_name, "Name des Z-Blocks")
        require_unique_name(st.session_state.blocks, clean_name, "name", "Z-Block")
        weights = [float(value) / 100.0 for value in edited["Gewicht [%]"].tolist()]
        require_weight_sum(weights)

        block_id = next_id(st.session_state.blocks, "block_id", "Z")
        members = _members_from_editor(
            block_id=block_id,
            process_id=process_id,
            edited=edited,
            include_weight=True,
        )
        add_block(
            {
                "block_id": block_id,
                "process_id": process_id,
                "name": clean_name,
                "block_type": "weighted",
            },
            members,
        )
        queue_toast(f"{block_id} – {clean_name} wurde angelegt.", icon="✅")
        request_navigation(
            "Modellierung",
            process_id=process_id,
            modeling_mode="Struktur",
        )
    except ValueError as exc:
        st.error(str(exc))


def _render_redundancy_editor(process_id: str, available_ids: list[str]) -> None:
    """Zeigt das Formular zum Anlegen eines redundanten Zwischenblocks an."""
    block_name = st.text_input(
        "Name des Z-Blocks",
        placeholder="z. B. Firewall-Funktion",
        key=f"redundancy_name_{process_id}",
    )

    component_options = _component_options(available_ids)
    selected_labels = st.multiselect(
        "Redundante Komponenten",
        options=list(component_options),
        key=f"redundancy_members_{process_id}",
    )
    selected_ids = [component_options[label] for label in selected_labels]

    st.caption(
        "Für Availability ist der Z-Block erst beeinträchtigt, wenn beide redundanten Komponenten "
        "gleichzeitig nicht verfügbar sind. Für Confidentiality, Integrity und Authenticity wird "
        "berücksichtigt, dass bereits die Beeinträchtigung einer gleichzeitig betriebenen oder "
        "erreichbaren Komponente den Z-Block betreffen kann. Diese Berechnung ist im Demonstrator "
        "auf genau zwei redundante Komponenten begrenzt."
    )

    if len(selected_ids) != 2:
        st.info("Wähle für den Redundanzblock aktuell genau zwei Komponenten aus.")
        return

    editor_data = _member_editor_dataframe(selected_ids, include_weight=False)
    edited = _member_data_editor(
        editor_data,
        include_weight=False,
        key=f"redundancy_editor_{process_id}_{'_'.join(selected_ids)}",
    )

    if not st.button(
        "Redundanzblock hinzufügen",
        type="primary",
        width="stretch",
        key=f"save_redundancy_{process_id}",
    ):
        return

    try:
        clean_name = require_text(block_name, "Name des Z-Blocks")
        require_unique_name(st.session_state.blocks, clean_name, "name", "Z-Block")

        block_id = next_id(st.session_state.blocks, "block_id", "Z")
        members = _members_from_editor(
            block_id=block_id,
            process_id=process_id,
            edited=edited,
            include_weight=False,
        )
        add_block(
            {
                "block_id": block_id,
                "process_id": process_id,
                "name": clean_name,
                "block_type": "redundancy",
            },
            members,
        )
        queue_toast(f"{block_id} – {clean_name} wurde angelegt.", icon="✅")
        request_navigation(
            "Modellierung",
            process_id=process_id,
            modeling_mode="Struktur",
        )
    except ValueError as exc:
        st.error(str(exc))


def _impact_inputs(
    prefix: str,
    defaults: dict[str, float] | None = None,
) -> dict[str, float]:
    """Zeigt und verarbeitet die Impact-Werte der vier Schutzziele."""
    defaults = defaults or {
        "impact_a": 0.0,
        "impact_c": 0.0,
        "impact_i": 0.0,
        "impact_au": 0.0,
    }
    c1, c2 = st.columns(2)
    c3, c4 = st.columns(2)

    with c1:
        impact_a = st.number_input(
            "Impact Av – Availability",
            help=("Jährlicher Referenzschaden bei vollständiger Nichtverfügbarkeit. "
                  "Die Ausfallkosten werden proportional zur Ausfalldauer angenommen."),
            min_value=0.0,
            value=float(defaults["impact_a"]),
            step=1000.0,
            key=f"{prefix}_a",
        )
    with c2:
        impact_c = st.number_input(
            "Impact Conf – Confidentiality",
            min_value=0.0,
            value=float(defaults["impact_c"]),
            step=1000.0,
            key=f"{prefix}_c",
        )
    with c3:
        impact_i = st.number_input(
            "Impact Int – Integrity",
            min_value=0.0,
            value=float(defaults["impact_i"]),
            step=1000.0,
            key=f"{prefix}_i",
        )
    with c4:
        impact_au = st.number_input(
            "Impact Au – Authenticity",
            min_value=0.0,
            value=float(defaults["impact_au"]),
            step=1000.0,
            key=f"{prefix}_au",
        )

    return {
        "impact_a": float(impact_a),
        "impact_c": float(impact_c),
        "impact_i": float(impact_i),
        "impact_au": float(impact_au),
    }


def _available_component_ids(
    process_id: str,
    *,
    exclude_usage_id: str | None = None,
    exclude_block_id: str | None = None,
) -> list[str]:
    """Liefert die Komponenten-IDs, die im aktuellen Prozess noch verwendet werden können."""
    direct = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["process_id"].astype(str) == process_id
    ]
    if exclude_usage_id is not None:
        direct = direct.loc[direct["usage_id"].astype(str) != str(exclude_usage_id)]

    members = st.session_state.block_members.loc[
        st.session_state.block_members["process_id"].astype(str) == process_id
    ]
    if exclude_block_id is not None:
        members = members.loc[members["block_id"].astype(str) != str(exclude_block_id)]

    used = set(direct["component_id"].astype(str)) | set(members["component_id"].astype(str))
    technical_children = set(
        st.session_state.technical_members.get("child_component_id", pd.Series(dtype=str)).astype(str)
    )
    return [
        str(component_id)
        for component_id in st.session_state.components["component_id"].astype(str)
        if component_id not in used and component_id not in technical_children
    ]


def _component_options(component_ids: list[str]) -> dict[str, str]:
    """Liefert die auswählbaren Komponenten für den aktuellen Prozess."""
    rows = st.session_state.components.loc[
        st.session_state.components["component_id"].astype(str).isin(component_ids)
    ]
    return {
        f"{row.component_id} – {row.name}": str(row.component_id)
        for row in rows.itertuples()
    }


def _label_for_component(component_id: str, options: dict[str, str]) -> str:
    """Erzeugt eine lesbare Auswahlbezeichnung für eine Komponente."""
    for label, value in options.items():
        if value == component_id:
            return label
    raise ValueError(f"Komponente {component_id} ist nicht auswählbar.")


def _component_row(component_id: str) -> pd.Series:
    """Verarbeitet Zeile einer Komponente."""
    rows = st.session_state.components.loc[
        st.session_state.components["component_id"].astype(str) == component_id
    ]
    if rows.empty:
        raise ValueError(f"Komponente {component_id} wurde nicht gefunden.")
    return rows.iloc[0]


def _block_members(block_id: str) -> pd.DataFrame:
    """Liefert die Mitglieder eines ausgewählten Zwischenblocks."""
    members = st.session_state.block_members.loc[
        st.session_state.block_members["block_id"].astype(str) == block_id
    ].copy()
    return members.merge(
        st.session_state.components[["component_id", "name"]],
        on="component_id",
        how="left",
    )


def _member_editor_dataframe(
    component_ids: list[str],
    include_weight: bool,
    existing_members: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Bereitet die Blockmitglieder für die Bearbeitung im Data Editor auf."""
    existing_lookup: dict[str, pd.Series] = {}
    if existing_members is not None and not existing_members.empty:
        existing_lookup = {
            str(row["component_id"]): row
            for _, row in existing_members.iterrows()
        }

    default_weights = _default_weights(len(component_ids)) if include_weight else [None] * len(component_ids)
    rows = []
    for component_id, default_weight in zip(component_ids, default_weights):
        component = _component_row(component_id)
        existing = existing_lookup.get(component_id)

        row = {
            "ID": component_id,
            "Komponente": component["name"],
            "Impact Av": float(existing["impact_a"]) if existing is not None else 0.0,
            "Impact Conf": float(existing["impact_c"]) if existing is not None else 0.0,
            "Impact Int": float(existing["impact_i"]) if existing is not None else 0.0,
            "Impact Au": float(existing["impact_au"]) if existing is not None else 0.0,
        }
        if include_weight:
            if existing is not None and pd.notna(existing["weight"]):
                row["Gewicht [%]"] = float(existing["weight"]) * 100.0
            else:
                row["Gewicht [%]"] = default_weight
        rows.append(row)

    columns = ["ID", "Komponente"]
    if include_weight:
        columns.append("Gewicht [%]")
    columns.extend(["Impact Av", "Impact Conf", "Impact Int", "Impact Au"])
    return pd.DataFrame(rows)[columns]


def _member_data_editor(
    dataframe: pd.DataFrame,
    *,
    include_weight: bool,
    key: str,
) -> pd.DataFrame:
    """Zeigt den Data Editor für die Mitglieder eines Zwischenblocks an."""
    config = {
        "ID": st.column_config.TextColumn(disabled=True),
        "Komponente": st.column_config.TextColumn(disabled=True),
        "Impact Av": st.column_config.NumberColumn(min_value=0.0, step=1000.0),
        "Impact Conf": st.column_config.NumberColumn(min_value=0.0, step=1000.0),
        "Impact Int": st.column_config.NumberColumn(min_value=0.0, step=1000.0),
        "Impact Au": st.column_config.NumberColumn(min_value=0.0, step=1000.0),
    }
    if include_weight:
        config["Gewicht [%]"] = st.column_config.NumberColumn(
            min_value=0.0,
            max_value=100.0,
            step=1.0,
        )

    return st.data_editor(
        dataframe,
        hide_index=True,
        width="stretch",
        key=key,
        column_config=config,
    )


def _default_weights(count: int) -> list[float]:
    """Erzeugt gleichmäßig verteilte Standardgewichte für neue Blockmitglieder."""
    base = round(100.0 / count, 2)
    weights = [base] * count
    weights[-1] = round(100.0 - sum(weights[:-1]), 2)
    return weights


def _render_weight_status(edited: pd.DataFrame) -> None:
    """Zeigt die aktuelle Summe der Gewichte eines gewichteten Blocks an."""
    weight_sum = float(edited["Gewicht [%]"].sum())
    if abs(weight_sum - 100.0) <= 1e-6:
        st.success("Gewichtssumme: 100 %")
    else:
        formatted_weight_sum = f"{weight_sum:.2f}".replace(".", ",")
        st.warning(
            f"Gewichtssumme: {formatted_weight_sum} % – erforderlich sind 100 %."
        )


def _members_from_editor(
    block_id: str,
    process_id: str,
    edited: pd.DataFrame,
    include_weight: bool,
) -> list[dict]:
    """Überführt die bearbeiteten Tabellenzeilen in Blockmitglieder."""
    members = []
    for _, row in edited.iterrows():
        impacts = {
            "impact_a": float(row["Impact Av"]),
            "impact_c": float(row["Impact Conf"]),
            "impact_i": float(row["Impact Int"]),
            "impact_au": float(row["Impact Au"]),
        }
        require_impacts(impacts)

        members.append(
            {
                "block_id": block_id,
                "process_id": process_id,
                "component_id": str(row["ID"]),
                "weight": float(row["Gewicht [%]"]) / 100.0 if include_weight else None,
                **impacts,
            }
        )
    return members


def _impact_defaults_from_row(row: pd.Series) -> dict[str, float]:
    """Liest vorhandene Impact-Werte als Standardwerte für ein Bearbeitungsformular aus."""
    return {
        "impact_a": float(row["impact_a"]),
        "impact_c": float(row["impact_c"]),
        "impact_i": float(row["impact_i"]),
        "impact_au": float(row["impact_au"]),
    }


def _format_probability(value: float) -> str:
    """Formatiert eine Wahrscheinlichkeit für die Ausgabe."""
    return f"{value * 100:.4f} %".replace(".", ",")


def _format_currency(value: float) -> str:
    """Formatiert einen Geldbetrag für die Ausgabe."""
    return f"{value:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
