"""Stellt die Erfassung und Bearbeitung der technischen Komponenten bereit.

Autor: Udo Schmidt
"""

from __future__ import annotations

from html import escape

import streamlit as st

from core.notifications import queue_toast
from core.navigation import request_navigation

from core.calculations import probability_of_unavailability
from core.engine import component_probability
from core.state import (
    add_component,
    clear_technical_decomposition,
    delete_component,
    next_id,
    set_technical_decomposition,
    update_component,
)
from core.technical import would_create_cycle
from core.validators import (
    probability_percent_to_decimal,
    require_text,
    require_unique_name,
)


def render_components() -> None:
    """Zeigt die Komponenten in der Streamlit-Oberfläche an."""
    from core.ui import page_header

    page_header(
        "Komponenten",
        "Technische Komponenten und ihre schutzzielspezifischen Probabilities.",
        "Stammdaten",
    )

    # Kein zusätzliches Navigations-Widget mehr:
    # Übersicht ist der Standard, + und Bearbeiten öffnen direkt den Inhalt.
    mode = str(st.session_state.get("component_page_mode", "Übersicht"))

    if mode == "Neu anlegen":
        _component_create_form()
    elif mode == "Bearbeiten":
        _component_edit_section()
    else:
        st.session_state["component_page_mode"] = "Übersicht"
        _component_table()


def _component_create_form() -> None:
    """Zeigt das Formular zum Anlegen einer neuen Komponente an."""
    back_col, title_col = st.columns([1.1, 5.9], vertical_alignment="center")
    with back_col:
        if st.button(
            "← Zurück",
            width="stretch",
            key="back_from_component_create",
        ):
            request_navigation(
                "Komponenten",
                page_mode="Übersicht",
            )

    with title_col:
        st.markdown("#### Neue Komponente")

    with st.container(border=True):
        name = st.text_input("Name der Komponente", placeholder="z. B. Jira")
        st.markdown("##### Probability bestimmen durch")
        selected_source = st.segmented_control(
            "Probability bestimmen durch",
            options=["Direkte Eingabe", "Technische Zerlegung"],
            default="Direkte Eingabe",
            key="create_component_probability_source",
            label_visibility="collapsed",
            width="stretch",
        )
        if selected_source is None:
            selected_source = "Direkte Eingabe"

        if selected_source == "Direkte Eingabe":
            input_values = _availability_inputs(prefix="create_component")
            probability_values = _security_goal_inputs(prefix="create_component")

            submitted = st.button(
                "Komponente hinzufügen",
                type="primary",
                width="stretch",
                key="add_direct_component",
            )
            if not submitted:
                return

            try:
                clean_name = require_text(name, "Name der Komponente")
                require_unique_name(
                    st.session_state.components,
                    clean_name,
                    column="name",
                    entity_name="Komponente",
                )
                failure_rate, repair_rate = _resolve_rates(input_values)
                probability_a = probability_of_unavailability(failure_rate, repair_rate)
                component_id = next_id(
                    st.session_state.components,
                    column="component_id",
                    prefix="K",
                )
                add_component(
                    _component_payload(
                        component_id=component_id,
                        name=clean_name,
                        failure_rate=failure_rate,
                        repair_rate=repair_rate,
                        probability_a=probability_a,
                        probability_values=probability_values,
                    )
                )
                queue_toast(f"{component_id} – {clean_name} wurde angelegt.", icon="✅")
                st.session_state["component_page_mode"] = "Übersicht"
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
            return

        component_id = next_id(
            st.session_state.components,
            column="component_id",
            prefix="K",
        )
        st.markdown("##### Technische Zerlegung")
        st.caption(
            "Die Probability dieser Komponente wird aus untergeordneten technischen Komponenten berechnet."
        )
        relation, selected_ids, weight_values, can_save = _technical_decomposition_inputs(
            component_id=component_id,
            components=st.session_state.components,
            current_relation="direct",
            current_child_ids=[],
            current_weights={},
            key_prefix="create_technical",
        )

        submitted = st.button(
            "Komponente hinzufügen",
            type="primary",
            width="stretch",
            key="add_technical_component",
            disabled=not can_save,
        )
        if not submitted:
            return

    component_added = False
    try:
        clean_name = require_text(name, "Name der Komponente")
        require_unique_name(
            st.session_state.components,
            clean_name,
            column="name",
            entity_name="Komponente",
        )

        # Direkte Werte bleiben als Rückfallwerte gespeichert, sind bei aktiver
        # technischer Zerlegung jedoch nicht wirksam.
        failure_rate = 0.001
        repair_rate = 0.5
        probability_a = probability_of_unavailability(failure_rate, repair_rate)
        probability_values = {"c": 1.0, "i": 1.0, "au": 1.0}
        add_component(
            _component_payload(
                component_id=component_id,
                name=clean_name,
                failure_rate=failure_rate,
                repair_rate=repair_rate,
                probability_a=probability_a,
                probability_values=probability_values,
            )
        )
        component_added = True
        set_technical_decomposition(
            component_id,
            relation,
            selected_ids,
            weight_values,
        )
        queue_toast(
            f"{component_id} – {clean_name} wurde mit technischer Zerlegung angelegt.",
            icon="✅",
        )
        st.session_state["component_page_mode"] = "Übersicht"
        st.rerun()
    except ValueError as exc:
        if component_added:
            delete_component(component_id)
        st.error(str(exc))

def _component_edit_section() -> None:
    """Zeigt den Bereich zum Bearbeiten einer bestehenden Komponente an."""
    back_col, title_col = st.columns([1.1, 5.9], vertical_alignment="center")
    with back_col:
        if st.button(
            "← Zurück",
            width="stretch",
            key="back_from_component_edit",
        ):
            request_navigation(
                "Komponenten",
                page_mode="Übersicht",
            )

    with title_col:
        st.markdown("#### Komponente bearbeiten")

    components = st.session_state.components
    if components.empty:
        st.info("Noch keine Komponenten zum Bearbeiten vorhanden.")
        return

    options = {
        f"{row.component_id} – {row.name}": str(row.component_id)
        for row in components.itertuples()
    }

    requested_component_id = st.session_state.pop("component_edit_request", None)
    if requested_component_id:
        requested_label = next(
            (
                label
                for label, value in options.items()
                if value == str(requested_component_id)
            ),
            None,
        )
        if requested_label:
            st.session_state["edit_component_selection"] = requested_label

    selected_label = st.selectbox(
        "Komponente auswählen",
        options=list(options),
        key="edit_component_selection",
    )
    component_id = options[selected_label]
    component = components.loc[
        components["component_id"].astype(str) == component_id
    ].iloc[0]

    current_mode = str(component.get("probability_mode", "direct") or "direct")
    current_source_label = (
        "Technische Zerlegung" if current_mode == "derived" else "Direkte Eingabe"
    )

    st.caption(
        "Die Komponenten-ID bleibt beim Bearbeiten stabil. Änderungen wirken automatisch auf "
        "alle Prozesse und Z-Blöcke, in denen die Komponente verwendet wird."
    )

    with st.container(border=True):
        st.markdown(f"#### {component_id} · {component['name']}")
        st.caption(f"Aktuelle Probability-Quelle: {current_source_label}")

        name = st.text_input(
            "Name der Komponente",
            value=str(component["name"]),
            key=f"edit_component_name_{component_id}",
        )

        st.markdown("##### Probability bestimmen durch")
        selected_source = st.segmented_control(
            "Probability bestimmen durch",
            options=["Direkte Eingabe", "Technische Zerlegung"],
            default=current_source_label,
            key=f"probability_source_{component_id}",
            label_visibility="collapsed",
            width="stretch",
        )
        if selected_source is None:
            selected_source = current_source_label

        if selected_source == "Direkte Eingabe":
            if current_mode == "derived":
                st.warning(
                    "Beim Speichern wird die aktuelle technische Zerlegung entfernt. "
                    "Danach gelten wieder die direkt eingegebenen Probabilities."
                )

            input_values = _availability_inputs(
                prefix=f"edit_component_{component_id}",
                default_failure_rate=float(component["failure_rate"]),
                default_repair_rate=float(component["repair_rate"]),
            )
            probability_values = _security_goal_inputs(
                prefix=f"edit_component_{component_id}",
                defaults=_direct_security_defaults(component),
            )

            if st.button(
                "Änderungen speichern",
                type="primary",
                width="stretch",
                key=f"save_direct_component_{component_id}",
            ):
                try:
                    clean_name = _validate_component_name(
                        components,
                        component_id,
                        name,
                    )
                    failure_rate, repair_rate = _resolve_rates(input_values)
                    probability_a = probability_of_unavailability(
                        failure_rate,
                        repair_rate,
                    )
                    if current_mode == "derived":
                        clear_technical_decomposition(component_id)
                    update_component(
                        component_id,
                        {
                            "name": clean_name,
                            "failure_rate": failure_rate,
                            "repair_rate": repair_rate,
                            "probability_a": probability_a,
                            "probability_c": probability_percent_to_decimal(probability_values["c"]),
                            "probability_i": probability_percent_to_decimal(probability_values["i"]),
                            "probability_au": probability_percent_to_decimal(probability_values["au"]),
                        },
                    )
                    queue_toast(f"{component_id} wurde aktualisiert.", icon="✅")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        else:
            _technical_decomposition_editor(
                component_id=component_id,
                component_name=name,
                components=components,
            )

    st.divider()
    _component_delete_section(component_id, str(component["name"]))


def _validate_component_name(components, component_id: str, name: str) -> str:
    """Validiert den Namen einer bestehenden Komponente."""
    clean_name = require_text(name, "Name der Komponente")
    require_unique_name(
        components,
        clean_name,
        column="name",
        entity_name="Komponente",
        exclude_column="component_id",
        exclude_value=component_id,
    )
    return clean_name


def _direct_security_defaults(component) -> dict[str, float]:
    """Liefert die gespeicherten direkten Security-Probabilities in Prozent."""
    defaults: dict[str, float] = {}
    for suffix in ("c", "i", "au"):
        raw_value = component.get(f"direct_probability_{suffix}", component.get(f"probability_{suffix}", 0.0))
        if _is_missing(raw_value):
            raw_value = component.get(f"probability_{suffix}", 0.0)
        defaults[suffix] = float(raw_value) * 100.0
    return defaults


def _component_table() -> None:
    """Zeigt die vorhandenen Komponenten als Tabelle an."""
    components = st.session_state.components
    if components.empty:
        with st.container(border=True):
            st.markdown("#### Noch keine Komponenten")
            st.write(
                "Hier legst du die technischen Komponenten des Modells an. "
                "Lege zuerst eine Komponente an."
            )
            if st.button(
                "＋ Erste Komponente anlegen",
                type="primary",
                width="stretch",
                key="empty_component_create",
            ):
                request_navigation(
                    "Komponenten",
                    page_mode="Neu anlegen",
                )
        return

    action_col, search_col = st.columns([1.2, 4.8], vertical_alignment="bottom")
    with action_col:
        if st.button(
            "＋ Komponente",
            type="primary",
            width="stretch",
            key="quick_add_component",
        ):
            request_navigation(
                "Komponenten",
                page_mode="Neu anlegen",
            )

    with search_col:
        query = st.text_input(
            "Komponenten durchsuchen",
            placeholder="Name oder ID",
            key="component_search",
        ).strip().lower()

    filtered = components.loc[
        components.apply(
            lambda row: (
                not query
                or query in str(row["component_id"]).lower()
                or query in str(row["name"]).lower()
            ),
            axis=1,
        )
    ]

    st.caption(
        f"{len(filtered)} von {len(components)} Komponenten"
        if query
        else f"{len(components)} Komponenten"
    )

    if filtered.empty:
        st.info("Keine Komponente entspricht der Suche.")
        return

    subcomponent_usage = _technical_parent_usage(
        components,
        st.session_state.technical_members,
    )

    for _, row in filtered.iterrows():
        component_id = str(row["component_id"])
        component_name = str(row["name"])

        with st.container(border=True):
            title_col, action_col = st.columns([5.5, 1], vertical_alignment="center")

            with title_col:
                st.markdown(f"**{component_id} · {component_name}**")
                parent_labels = subcomponent_usage.get(component_id, [])
                if parent_labels:
                    parent_text = ", ".join(parent_labels)
                    st.markdown(
                        '<div class="component-subcomponent-status">'
                        '<span class="component-subcomponent-badge">Unterkomponente</span>'
                        f'<span class="component-subcomponent-parent">Verwendet in {escape(parent_text)}</span>'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                    st.caption(
                        "Technisch gebunden: keine separate Zuordnung zu Prozessen, "
                        "Z-Blöcken oder einer weiteren übergeordneten Komponente."
                    )
                st.caption(
                    " · ".join(
                        [
                            f"Av {_format_percent_de(component_probability(row, 'A'), 3)}",
                            f"Conf {_format_percent_de(component_probability(row, 'C'), 3)}",
                            f"Int {_format_percent_de(component_probability(row, 'I'), 3)}",
                            f"Au {_format_percent_de(component_probability(row, 'Au'), 3)}",
                        ]
                    )
                )
                probability_source = (
                    "Technische Zerlegung"
                    if str(row.get("probability_mode", "direct")) == "derived"
                    else "Direkte Eingabe"
                )
                st.caption(f"Probability-Quelle: {probability_source}")

            with action_col:
                if st.button(
                    "Bearbeiten",
                    width="stretch",
                    key=f"edit_component_from_list_{component_id}",
                ):
                    request_navigation(
                        "Komponenten",
                        component_id=component_id,
                    )

    with st.expander("Technische Availability-Parameter"):
        display = filtered.copy().rename(
            columns={
                "component_id": "ID",
                "name": "Komponente",
                "failure_rate": "λ [1/h]",
                "repair_rate": "μ [1/h]",
                "probability_mode": "Probability-Quelle",
            }
        )
        display["Probability-Quelle"] = display["Probability-Quelle"].replace(
            {"direct": "Direkte Eingabe", "derived": "Technische Zerlegung"}
        )
        derived_mask = display["Probability-Quelle"] == "Technische Zerlegung"
        display.loc[derived_mask, ["λ [1/h]", "μ [1/h]"]] = None
        display["Technische Nutzung"] = [
            (
                "Unterkomponente von " + ", ".join(subcomponent_usage.get(str(component_id), []))
                if subcomponent_usage.get(str(component_id))
                else "Eigenständig"
            )
            for component_id in display["ID"]
        ]
        st.dataframe(
            display[[
                "ID",
                "Komponente",
                "Technische Nutzung",
                "Probability-Quelle",
                "λ [1/h]",
                "μ [1/h]",
            ]],
            width="stretch",
            hide_index=True,
        )


def _technical_parent_usage(components, technical_members) -> dict[str, list[str]]:
    """Ordnet Unterkomponenten ihren übergeordneten technischen Komponenten zu."""
    if technical_members.empty:
        return {}

    names = {
        str(row.component_id): str(row.name)
        for row in components.itertuples()
    }
    usage: dict[str, list[str]] = {}
    ordered = technical_members.copy()
    if "sort_order" in ordered.columns:
        ordered = ordered.sort_values(
            ["parent_component_id", "sort_order"],
            kind="stable",
        )

    for row in ordered.itertuples():
        child_id = str(row.child_component_id)
        parent_id = str(row.parent_component_id)
        parent_name = names.get(parent_id, "")
        parent_label = (
            f"{parent_id} · {parent_name}"
            if parent_name
            else parent_id
        )
        labels = usage.setdefault(child_id, [])
        if parent_label not in labels:
            labels.append(parent_label)
    return usage


def _format_percent_de(value: float, digits: int = 3) -> str:
    """Formatiert percent de für die Ausgabe."""
    return f"{float(value) * 100:.{digits}f} %".replace(".", ",")


def _availability_inputs(
    *,
    prefix: str,
    default_failure_rate: float = 0.001,
    default_repair_rate: float = 0.5,
) -> dict[str, float]:
    """Zeigt und verarbeitet die Eingaben für Ausfall- und Wiederherstellungsrate."""
    st.markdown("#### Availability")

    col1, col2 = st.columns(2)
    with col1:
        failure_rate = st.number_input(
            "Ausfallrate λ [1/h]",
            min_value=0.0,
            value=float(default_failure_rate),
            format="%.6f",
            help=(
                "Ausfallrate pro Stunde. Bei konstanter Rate entspricht 1/λ der "
                "mittleren Betriebsdauer zwischen zwei Ausfällen."
            ),
            key=f"{prefix}_failure_rate",
        )
    with col2:
        repair_rate = st.number_input(
            "Wiederherstellungsrate μ [1/h]",
            min_value=0.000001,
            value=float(default_repair_rate),
            format="%.6f",
            help=(
                "Wiederherstellungsrate pro Stunde. Bei konstanter Rate entspricht 1/μ der "
                "mittleren Wiederherstellungsdauer (MDT)."
            ),
            key=f"{prefix}_repair_rate",
        )

    return {
        "failure_rate": float(failure_rate),
        "repair_rate": float(repair_rate),
    }


def _security_goal_inputs(
    *,
    prefix: str,
    defaults: dict[str, float] | None = None,
) -> dict[str, float]:
    """Zeigt und verarbeitet die jährlichen Probabilities der weiteren Schutzziele."""
    defaults = defaults or {"c": 1.0, "i": 1.0, "au": 1.0}
    st.markdown("#### Weitere Schutzziele")
    c1, c2, c3 = st.columns(3)

    with c1:
        probability_c = st.number_input(
            "P_Conf · Confidentiality [%]",
            min_value=0.0,
            max_value=100.0,
            value=float(defaults["c"]),
            step=0.1,
            key=f"{prefix}_probability_c",
        )
    with c2:
        probability_i = st.number_input(
            "P_Int · Integrity [%]",
            min_value=0.0,
            max_value=100.0,
            value=float(defaults["i"]),
            step=0.1,
            key=f"{prefix}_probability_i",
        )
    with c3:
        probability_au = st.number_input(
            "P_Au · Authenticity [%]",
            min_value=0.0,
            max_value=100.0,
            value=float(defaults["au"]),
            step=0.1,
            key=f"{prefix}_probability_au",
        )

    return {"c": float(probability_c), "i": float(probability_i), "au": float(probability_au)}


def _resolve_rates(values: dict[str, float]) -> tuple[float, float]:
    """Ermittelt Ausfall- und Wiederherstellungsrate aus den vorhandenen Eingaben."""
    return float(values["failure_rate"]), float(values["repair_rate"])


def _component_payload(
    *,
    component_id: str,
    name: str,
    failure_rate: float,
    repair_rate: float,
    probability_a: float,
    probability_values: dict[str, float],
) -> dict:
    """Baut aus den Formulareingaben den Datensatz einer Komponente auf."""
    return {
        "component_id": component_id,
        "name": name,
        "failure_rate": float(failure_rate),
        "repair_rate": float(repair_rate),
        "probability_a": float(probability_a),
        "probability_c": probability_percent_to_decimal(probability_values["c"]),
        "probability_i": probability_percent_to_decimal(probability_values["i"]),
        "probability_au": probability_percent_to_decimal(probability_values["au"]),
        "direct_probability_c": probability_percent_to_decimal(probability_values["c"]),
        "direct_probability_i": probability_percent_to_decimal(probability_values["i"]),
        "direct_probability_au": probability_percent_to_decimal(probability_values["au"]),
        "probability_mode": "direct",
    }


def _technical_decomposition_editor(
    *,
    component_id: str,
    component_name: str,
    components,
) -> None:
    """Zeigt die technische Zerlegung als eigenständige Probability-Quelle."""
    st.markdown("##### Technische Zerlegung")
    st.caption(
        "Die Probability dieser Komponente wird aus untergeordneten technischen Komponenten berechnet."
    )

    decompositions = st.session_state.technical_decompositions
    members = st.session_state.technical_members

    current_rows = decompositions.loc[
        decompositions["parent_component_id"].astype(str) == str(component_id)
    ]
    current_relation = (
        str(current_rows.iloc[0]["relation_type"])
        if not current_rows.empty
        else "direct"
    )
    current_members = members.loc[
        members["parent_component_id"].astype(str) == str(component_id)
    ].sort_values("sort_order", kind="stable")
    current_child_ids = current_members["child_component_id"].astype(str).tolist()
    current_weights = {
        str(row["child_component_id"]): float(row["weight"])
        for _, row in current_members.iterrows()
        if row.get("weight") is not None and not _is_missing(row.get("weight"))
    }

    relation, selected_ids, weight_values, can_save = _technical_decomposition_inputs(
        component_id=component_id,
        components=components,
        current_relation=current_relation,
        current_child_ids=current_child_ids,
        current_weights=current_weights,
        key_prefix=f"edit_technical_{component_id}",
    )

    if st.button(
        "Änderungen speichern",
        type="primary",
        width="stretch",
        key=f"save_technical_decomposition_{component_id}",
        disabled=not can_save,
    ):
        try:
            clean_name = _validate_component_name(
                components,
                component_id,
                component_name,
            )
            set_technical_decomposition(
                component_id,
                relation,
                selected_ids,
                weight_values,
            )
            update_component(component_id, {"name": clean_name})
            queue_toast(
                f"{component_id} wurde mit technischer Zerlegung aktualisiert.",
                icon="✅",
            )
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def _technical_decomposition_inputs(
    *,
    component_id: str,
    components,
    current_relation: str,
    current_child_ids: list[str],
    current_weights: dict[str, float],
    key_prefix: str,
) -> tuple[str, list[str], dict[str, float], bool]:
    """Zeigt die Eingaben für eine technische Zerlegung bei Anlage und Bearbeitung."""
    members = st.session_state.technical_members
    base_members = members.loc[
        members["parent_component_id"].astype(str) != str(component_id)
    ].copy()
    candidate_ids: list[str] = []
    labels_by_id: dict[str, str] = {}
    process_used = set(st.session_state.direct_usages["component_id"].astype(str))
    process_used.update(st.session_state.block_members["component_id"].astype(str))
    assigned_elsewhere = set(base_members["child_component_id"].astype(str))

    for row in components.itertuples():
        candidate_id = str(row.component_id)
        if candidate_id == str(component_id):
            continue
        if candidate_id in process_used or candidate_id in assigned_elsewhere:
            continue
        if would_create_cycle(str(component_id), candidate_id, base_members):
            continue
        candidate_ids.append(candidate_id)
        labels_by_id[candidate_id] = f"{candidate_id} · {row.name}"

    if len(candidate_ids) < 2:
        st.info(
            "Für eine technische Zerlegung müssen mindestens zwei verfügbare "
            "Unterkomponenten vorhanden sein."
        )
        return current_relation, [], {}, False

    relation_labels = {
        "direct": "Direkte Abhängigkeit",
        "redundancy": "Redundanz",
        "weighted": "Gewichteter funktionaler Anteil",
    }
    relation_keys = list(relation_labels)
    relation = st.selectbox(
        "Verknüpfungsform",
        options=relation_keys,
        index=(
            relation_keys.index(current_relation)
            if current_relation in relation_keys
            else 0
        ),
        format_func=lambda value: relation_labels[value],
        key=f"{key_prefix}_relation",
        help=(
            "Direkte Abhängigkeit: alle Unterkomponenten werden benötigt. "
            "Redundanz: mindestens eine Alternative hält die Funktion verfügbar. "
            "Gewichtet: die Unterkomponenten tragen anteilig zur Funktion bei."
        ),
    )

    default_labels = [
        labels_by_id[child_id]
        for child_id in current_child_ids
        if child_id in labels_by_id
    ]
    selected_labels = st.multiselect(
        "Unterkomponenten auswählen",
        options=[labels_by_id[value] for value in candidate_ids],
        default=default_labels,
        key=f"{key_prefix}_children",
        help="Unterkomponenten können selbst wiederum technisch zerlegt werden.",
        placeholder="Mindestens zwei Unterkomponenten auswählen",
    )
    id_by_label = {
        label: component_id_
        for component_id_, label in labels_by_id.items()
    }
    selected_ids = [id_by_label[label] for label in selected_labels]

    weight_values: dict[str, float] = {}
    if relation == "weighted" and selected_ids:
        st.markdown("**Funktionale Anteile**")
        columns = st.columns(min(3, max(1, len(selected_ids))))
        default_weight = 1.0 / len(selected_ids)
        for index, child_id in enumerate(selected_ids):
            with columns[index % len(columns)]:
                value = st.number_input(
                    labels_by_id[child_id],
                    min_value=0.0,
                    max_value=100.0,
                    value=float(current_weights.get(child_id, default_weight) * 100.0),
                    step=1.0,
                    key=f"{key_prefix}_weight_{child_id}",
                )
                weight_values[child_id] = float(value) / 100.0

        weight_sum = sum(weight_values.values())
        if abs(weight_sum - 1.0) > 1e-6:
            st.warning(
                "Die funktionalen Anteile müssen zusammen 100 % ergeben. "
                f"Aktuell: {weight_sum * 100:.1f} %.".replace(".", ",")
            )

    if selected_ids:
        st.markdown("**Ausgewählte Unterkomponenten**")
        _render_technical_child_cards(
            selected_ids,
            components,
            relation=relation,
            weights=weight_values,
        )

    valid_weights = (
        relation != "weighted"
        or (
            len(selected_ids) >= 2
            and abs(sum(weight_values.values()) - 1.0) <= 1e-6
        )
    )
    return relation, selected_ids, weight_values, len(selected_ids) >= 2 and valid_weights

def _render_technical_child_cards(
    selected_ids: list[str],
    components,
    *,
    relation: str,
    weights: dict[str, float],
) -> None:
    """Zeigt die ausgewählten Unterkomponenten mit ihren wirksamen Probabilities."""
    for row_start in range(0, len(selected_ids), 2):
        columns = st.columns(2)
        for offset, child_id in enumerate(selected_ids[row_start:row_start + 2]):
            child_rows = components.loc[
                components["component_id"].astype(str) == str(child_id)
            ]
            if child_rows.empty:
                continue
            child = child_rows.iloc[0]
            with columns[offset]:
                with st.container(border=True):
                    st.markdown(f"**{child_id} · {child['name']}**")
                    source = (
                        "Technische Zerlegung"
                        if str(child.get("probability_mode", "direct")) == "derived"
                        else "Direkte Eingabe"
                    )
                    detail = f"Probability-Quelle: {source}"
                    if relation == "weighted" and child_id in weights:
                        detail += f" · Anteil {weights[child_id] * 100:.1f} %".replace(".", ",")
                    st.caption(detail)
                    st.markdown(
                        " · ".join(
                            [
                                f"**Av** {_format_percent_de(component_probability(child, 'A'))}",
                                f"**Conf** {_format_percent_de(component_probability(child, 'C'))}",
                                f"**Int** {_format_percent_de(component_probability(child, 'I'))}",
                                f"**Au** {_format_percent_de(component_probability(child, 'Au'))}",
                            ]
                        )
                    )


def _is_missing(value: object) -> bool:
    try:
        import pandas as pd
        return bool(pd.isna(value))
    except Exception:
        return value is None


def _component_delete_section(component_id: str, component_name: str) -> None:
    """Zeigt den Bereich zum Löschen einer Komponente an."""
    st.markdown("#### Komponente löschen")

    parent_ids = list(dict.fromkeys(
        st.session_state.technical_members.loc[
            st.session_state.technical_members["child_component_id"].astype(str) == str(component_id),
            "parent_component_id",
        ].astype(str)
    ))
    if parent_ids:
        parent_labels: list[str] = []
        for parent_id in parent_ids:
            parent_rows = st.session_state.components.loc[
                st.session_state.components["component_id"].astype(str) == parent_id
            ]
            if parent_rows.empty:
                parent_labels.append(parent_id)
            else:
                parent_labels.append(f"{parent_id} · {parent_rows.iloc[0]['name']}")
        st.warning(
            f"{component_id} · {component_name} wird als Unterkomponente von "
            f"{', '.join(parent_labels)} verwendet. Entferne die Komponente zuerst aus "
            "der technischen Zerlegung."
        )
        return

    st.caption(
        "Dabei werden auch die zugehörigen Verknüpfungen in der Modellierung entfernt. "
        "Betroffene Z-Blöcke und eigene technische Zerlegungen können ebenfalls entfernt werden."
    )

    if st.button(
        "Komponente löschen",
        width="stretch",
        key=f"delete_component_{component_id}",
    ):
        _delete_component_dialog(component_id, component_name)


@st.dialog("Komponente löschen?")
def _delete_component_dialog(component_id: str, component_name: str) -> None:
    """Zeigt den Bestätigungsdialog zum Löschen einer Komponente an."""
    st.write(f"**{component_id} · {component_name}** wirklich löschen?")
    st.warning(
        "Zugehörige Nutzungen werden entfernt. "
        "Betroffene Z-Blöcke und technische Zerlegungen können ebenfalls entfernt werden."
    )

    cancel_col, delete_col = st.columns(2)

    with cancel_col:
        if st.button(
            "Abbrechen",
            width="stretch",
            key=f"cancel_component_delete_{component_id}",
        ):
            st.rerun()

    with delete_col:
        if st.button(
            "Endgültig löschen",
            type="primary",
            width="stretch",
            key=f"confirm_component_delete_{component_id}",
        ):
            delete_component(component_id)
            queue_toast(
                f"{component_id} – {component_name} wurde gelöscht.",
                icon="🗑️",
            )
            st.session_state["component_page_mode"] = "Übersicht"
            st.rerun()
