"""Erzeugt die interaktiven HTML-Darstellungen der Reliability Block Diagrams.

Autor: Udo Schmidt
"""

from __future__ import annotations

from html import escape
import json

import pandas as pd

from core.engine import (
    GOALS,
    calculate_block,
    calculate_direct_usage,
    component_probability,
)
from core.technical import technical_children, technical_decomposition_roots, technical_relation_label


GOAL_ORDER = ["A", "C", "I", "Au"]
GOAL_LABELS = {
    "A": "Av – Availability",
    "C": "Conf – Confidentiality",
    "I": "Int – Integrity",
    "Au": "Au – Authenticity",
}
GOAL_SHORT_LABELS = {
    "A": "Av",
    "C": "Conf",
    "I": "Int",
    "Au": "Au",
}


# Gesamtdarstellung des RBD für die interaktive Webansicht.
def full_rbd_page_html(
    *,
    business_name: str,
    processes: pd.DataFrame,
    process_results: pd.DataFrame,
    business_results: pd.DataFrame,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_decompositions: pd.DataFrame | None = None,
    technical_members: pd.DataFrame | None = None,
) -> str:
    """Rendert das vollständige RBD auf einer Seite inklusive Klickdetails."""
    technical_decompositions = (
        technical_decompositions
        if technical_decompositions is not None
        else pd.DataFrame(columns=["parent_component_id", "relation_type"])
    )
    technical_members = (
        technical_members
        if technical_members is not None
        else pd.DataFrame(columns=["parent_component_id", "child_component_id", "weight", "sort_order"])
    )
    detail_registry: dict[str, dict] = {}

    business_html = business_layer_html(
        business_name,
        business_results,
        detail_registry=detail_registry,
    )
    process_html = process_layer_html(
        processes,
        process_results,
        detail_registry=detail_registry,
    )

    technical_sections: list[str] = []
    ordered_processes = processes.sort_values("sort_order").reset_index(drop=True)

    for _, process in ordered_processes.iterrows():
        process_id = str(process["process_id"])
        process_name = str(process["name"])
        technical_sections.append(
            f"""
            <section class="rbd-page-process">
                <div class="rbd-page-process-head">
                    <div>
                        <span>{escape(process_id)}</span>
                        <strong>{escape(process_name)}</strong>
                    </div>
                </div>
                {process_detail_html(
                    process_id=process_id,
                    components=components,
                    direct_usages=direct_usages,
                    blocks=blocks,
                    block_members=block_members,
                    detail_registry=detail_registry,
                    process_name=process_name,
                )}
            </section>
            """
        )

    technical_detail_html = technical_detail_layer_html(
        components=components,
        direct_usages=direct_usages,
        block_members=block_members,
        technical_decompositions=technical_decompositions,
        technical_members=technical_members,
    )
    technical_detail_section = ""
    if technical_detail_html:
        technical_detail_section = f"""
        <section class="rbd-page-section">
            <div class="rbd-page-section-head">
                <span>04</span>
                <div>
                    <strong>Technische Detailebene</strong>
                    <small>Unterkomponenten und rekursive Probability-Berechnung der technisch zerlegten Bausteine</small>
                </div>
            </div>
            {technical_detail_html}
        </section>
        """

    detail_json = _safe_json(detail_registry)

    return f"""
    <div id="rbd-interactive-root" class="rbd-page-native">
        <div class="rbd-click-hint">
            Das vollständige RBD ist sichtbar. Klicke auf ein Businessobjekt, einen Prozess, einen technischen Baustein
            oder einen Z-Block, um zusätzliche Details zu öffnen.
        </div>

        <section class="rbd-page-section">
            <div class="rbd-page-section-head">
                <span>01</span>
                <div>
                    <strong>Businessobjektebene</strong>
                    <small>Aggregierte Bewertung des Businessobjekts</small>
                </div>
            </div>
            {business_html}
        </section>

        <section class="rbd-page-section">
            <div class="rbd-page-section-head">
                <span>02</span>
                <div>
                    <strong>Prozessebene</strong>
                    <small>Fachliche Prozessschritte in definierter Reihenfolge</small>
                </div>
            </div>
            {process_html}
        </section>

        <section class="rbd-page-section">
            <div class="rbd-page-section-head">
                <span>03</span>
                <div>
                    <strong>Technische Ebene</strong>
                    <small>Direkt wirksame technische Bausteine und Z-Blöcke je Prozessschritt</small>
                </div>
            </div>
            {''.join(technical_sections)}
        </section>

        {technical_detail_section}

        <dialog class="rbd-detail-dialog" aria-labelledby="rbd-detail-title">
            <div class="rbd-detail-dialog-inner">
                <div class="rbd-detail-dialog-head">
                    <div>
                        <div class="rbd-detail-kicker" id="rbd-detail-kicker">Details</div>
                        <h3 id="rbd-detail-title">Baustein</h3>
                        <p id="rbd-detail-subtitle"></p>
                    </div>
                    <div class="rbd-detail-actions">
                        <button type="button" class="rbd-detail-edit" hidden>Bearbeiten</button>
                        <button type="button" class="rbd-detail-close" aria-label="Details schließen">×</button>
                    </div>
                </div>

                <div id="rbd-detail-meta" class="rbd-detail-meta"></div>

                <div class="rbd-detail-table-wrap">
                    <table class="rbd-detail-table">
                        <thead>
                            <tr>
                                <th>Schutzziel</th>
                                <th>Impact</th>
                                <th>Probability</th>
                                <th>Risikowert</th>
                            </tr>
                        </thead>
                        <tbody id="rbd-detail-goals"></tbody>
                    </table>
                </div>
            </div>
        </dialog>

        <script>
        (() => {{
            const root = document.getElementById("rbd-interactive-root");
            if (!root || root.dataset.rbdBound === "1") return;
            root.dataset.rbdBound = "1";

            const detailData = {detail_json};
            const dialog = root.querySelector(".rbd-detail-dialog");
            const closeButton = root.querySelector(".rbd-detail-close");
            const editButton = root.querySelector(".rbd-detail-edit");
            const title = root.querySelector("#rbd-detail-title");
            const kicker = root.querySelector("#rbd-detail-kicker");
            const subtitle = root.querySelector("#rbd-detail-subtitle");
            const meta = root.querySelector("#rbd-detail-meta");
            const goalBody = root.querySelector("#rbd-detail-goals");

            const openDetail = (key) => {{
                const item = detailData[key];
                if (!item || !dialog) return;

                kicker.textContent = item.kind || "Details";
                title.textContent = item.title || "Baustein";
                subtitle.textContent = item.subtitle || "";

                if (item.edit && editButton) {{
                    editButton.hidden = false;
                    editButton.dataset.view = item.edit.view || "";
                    editButton.dataset.process = item.edit.process || "";
                    editButton.dataset.elementType = item.edit.element_type || "";
                    editButton.dataset.elementId = item.edit.element_id || "";
                }} else if (editButton) {{
                    editButton.hidden = true;
                    editButton.dataset.view = "";
                    editButton.dataset.process = "";
                    editButton.dataset.elementType = "";
                    editButton.dataset.elementId = "";
                }}

                meta.replaceChildren();
                (item.meta || []).forEach(([label, value]) => {{
                    const box = document.createElement("div");
                    box.className = "rbd-detail-meta-item";

                    const labelEl = document.createElement("span");
                    labelEl.textContent = label;

                    const valueEl = document.createElement("strong");
                    valueEl.textContent = value;

                    box.append(labelEl, valueEl);
                    meta.appendChild(box);
                }});

                goalBody.replaceChildren();
                (item.goals || []).forEach((goal) => {{
                    const row = document.createElement("tr");
                    [goal.label, goal.impact, goal.probability, goal.risk].forEach((value, index) => {{
                        const cell = document.createElement(index === 0 ? "th" : "td");
                        cell.textContent = value;
                        row.appendChild(cell);
                    }});
                    goalBody.appendChild(row);
                }});

                if (typeof dialog.showModal === "function") {{
                    dialog.showModal();
                }} else {{
                    dialog.setAttribute("open", "");
                }}
            }};

            root.querySelectorAll("[data-rbd-detail]").forEach((node) => {{
                node.addEventListener("click", () => openDetail(node.dataset.rbdDetail));
                node.addEventListener("keydown", (event) => {{
                    if (event.key === "Enter" || event.key === " ") {{
                        event.preventDefault();
                        openDetail(node.dataset.rbdDetail);
                    }}
                }});
            }});

            editButton?.addEventListener("click", () => {{
                const view = editButton.dataset.view;
                if (!view) return;

                /*
                 * Wichtig: kein vollständiger Browser-Reload.
                 * Ein kompletter Browser-Reload würde eine neue Streamlit-Session
                 * erzeugen und damit die im Session State liegenden Projektdaten verlieren.
                 *
                 * Stattdessen schreiben wir den einmaligen Deep Link nur in die URL
                 * und lösen anschließend den vorhandenen Streamlit-Navigations-Widget
                 * aus. Der normale Streamlit-Rerun behält die Session bei.
                 */
                const url = new URL(window.location.href);

                // Persistenz-ID in der URL behalten und nur alte Deep-Link-Werte ersetzen.
                ["view", "process", "element_type", "element_id"].forEach((key) => {{
                    url.searchParams.delete(key);
                }});
                url.searchParams.set("view", view);

                if (editButton.dataset.process) {{
                    url.searchParams.set("process", editButton.dataset.process);
                }}
                if (editButton.dataset.elementType) {{
                    url.searchParams.set("element_type", editButton.dataset.elementType);
                }}
                if (editButton.dataset.elementId) {{
                    url.searchParams.set("element_id", editButton.dataset.elementId);
                }}

                window.history.replaceState({{}}, "", url.toString());

                const radioGroups = Array.from(
                    document.querySelectorAll('div[data-testid="stRadio"]')
                );
                const mainNavigation = radioGroups[0];
                const labels = mainNavigation
                    ? Array.from(mainNavigation.querySelectorAll("label"))
                    : [];

                const targetLabel = labels.find((label) => {{
                    const text = (label.textContent || "").trim();
                    return text === view || text.includes(view);
                }});

                if (targetLabel) {{
                    const input = targetLabel.querySelector('input[type="radio"]');
                    if (input) {{
                        input.click();
                    }} else {{
                        targetLabel.click();
                    }}
                }} else {{
                    /*
                     * Kein harter Reload als Fallback: so bleiben Projektdaten sicher erhalten.
                     * Der Nutzer kann weiterhin manuell zur Modellierung wechseln.
                     */
                    editButton.textContent = "Bitte Modellierung oben öffnen";
                    editButton.disabled = true;
                }}
            }});

            closeButton?.addEventListener("click", () => dialog.close());
            dialog?.addEventListener("click", (event) => {{
                if (event.target === dialog) dialog.close();
            }});
        }})();
        </script>
    </div>
    """


def business_layer_html(
    business_name: str,
    business_results: pd.DataFrame,
    *,
    detail_registry: dict[str, dict] | None = None,
) -> str:
    """Erzeugt die HTML-Darstellung der Business-Ebene im interaktiven RBD."""
    values = _rows_to_values(business_results)
    title = business_name.strip() or "Businessobjekt"

    detail_key = None
    if detail_registry is not None:
        detail_key = "business"
        detail_registry[detail_key] = _detail_payload(
            kind="Businessobjekt",
            title=title,
            subtitle="Aggregierte Businessbewertung",
            values=values,
            meta=[
                ("Ebene", "Businessobjektebene"),
                ("Schutzziele", "Av · Conf · Int · Au"),
            ],
        )

    return (
        '<div class="rbd-native rbd-native-single">'
        + _value_card(
            title,
            values,
            meta="Businessobjekt",
            detail_key=detail_key,
        )
        + "</div>"
    )


def process_layer_html(
    processes: pd.DataFrame,
    process_results: pd.DataFrame,
    *,
    detail_registry: dict[str, dict] | None = None,
) -> str:
    """Erzeugt die HTML-Darstellung der Prozessebene im interaktiven RBD."""
    ordered = processes.sort_values("sort_order").reset_index(drop=True)
    items: list[str] = [_terminal("Start")]

    for _, process in ordered.iterrows():
        process_id = str(process["process_id"])
        rows = process_results.loc[
            process_results["process_id"].astype(str) == process_id
        ]
        values = _rows_to_values(rows)

        detail_key = None
        if detail_registry is not None:
            detail_key = f"process:{process_id}"
            meta = [
                ("Prozess-ID", process_id),
                ("Position", str(int(process["sort_order"]))),
            ]
            description = str(process.get("description", "") or "").strip()
            if description:
                meta.append(("Beschreibung", description))

            detail_registry[detail_key] = _detail_payload(
                kind="Prozess",
                title=f"{process_id} · {str(process['name'])}",
                subtitle="Aggregierter Prozesswert",
                values=values,
                meta=meta,
            )

        items.append(_connector())
        items.append(
            _value_card(
                f"{process_id} · {str(process['name'])}",
                values,
                meta="Prozess",
                detail_key=detail_key,
            )
        )

    items.extend([_connector(), _terminal("Ende")])
    return (
        '<div class="rbd-native-scroll">'
        '<div class="rbd-native rbd-native-flow">'
        + "".join(items)
        + "</div></div>"
    )




def technical_detail_layer_html(
    *,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_decompositions: pd.DataFrame,
    technical_members: pd.DataFrame,
) -> str:
    """Erzeugt die rekursive RBD-Darstellung der optionalen technischen Detailebene."""
    process_component_ids: list[str] = []
    if not direct_usages.empty:
        process_component_ids.extend(direct_usages["component_id"].astype(str).tolist())
    if not block_members.empty:
        process_component_ids.extend(block_members["component_id"].astype(str).tolist())
    process_component_ids = list(dict.fromkeys(process_component_ids))

    roots = technical_decomposition_roots(process_component_ids, technical_decompositions)
    if not roots:
        return ""

    root_html = [
        _technical_tree_node_html(
            root_id,
            components=components,
            technical_decompositions=technical_decompositions,
            technical_members=technical_members,
            edge_meta="Prozesswirksamer technischer Baustein",
        )
        for root_id in roots
    ]
    return '<div class="rbd-tech-detail-list">' + "".join(root_html) + "</div>"


def _technical_tree_node_html(
    component_id: str,
    *,
    components: pd.DataFrame,
    technical_decompositions: pd.DataFrame,
    technical_members: pd.DataFrame,
    edge_meta: str = "",
) -> str:
    """Rendert eine Komponente mit ihrer technischen Unterstruktur rekursiv."""
    component_rows = components.loc[
        components["component_id"].astype(str) == str(component_id)
    ]
    if component_rows.empty:
        return ""
    component = component_rows.iloc[0]

    decomposition_rows = technical_decompositions.loc[
        technical_decompositions["parent_component_id"].astype(str) == str(component_id)
    ]
    relation_type = None
    if not decomposition_rows.empty:
        relation_type = str(decomposition_rows.iloc[0]["relation_type"])

    probability_card = _technical_probability_card(
        f"{component_id} · {str(component['name'])}",
        component,
        meta=(
            f"{edge_meta} · {technical_relation_label(relation_type)}"
            if relation_type is not None and edge_meta
            else technical_relation_label(relation_type)
            if relation_type is not None
            else edge_meta or "Direkte Probability-Eingabe"
        ),
    )

    if relation_type is None:
        return f'<div class="rbd-tech-tree-node rbd-tech-tree-leaf">{probability_card}</div>'

    children = technical_children(component_id, technical_members)
    child_html: list[str] = []
    for _, member in children.iterrows():
        child_id = str(member["child_component_id"])
        meta = "Unterkomponente"
        if relation_type == "weighted" and pd.notna(member.get("weight")):
            meta += f" · Gewicht {_fmt_probability(float(member['weight']))}"
        child_html.append(
            _technical_tree_node_html(
                child_id,
                components=components,
                technical_decompositions=technical_decompositions,
                technical_members=technical_members,
                edge_meta=meta,
            )
        )

    return f"""
    <div class="rbd-tech-tree-node">
        {probability_card}
        <div class="rbd-tech-tree-relation">
            <span>{escape(technical_relation_label(relation_type))}</span>
            <small>Probability wird aus den Unterkomponenten berechnet</small>
        </div>
        <div class="rbd-tech-tree-children">{''.join(child_html)}</div>
    </div>
    """


def _technical_probability_card(title: str, component: pd.Series, *, meta: str = "") -> str:
    """Erzeugt eine Probability-Karte ohne prozessbezogenen Impact für die technische Detailebene."""
    rows = "".join(
        f"<tr><th>{escape(GOAL_SHORT_LABELS[goal])}</th>"
        f"<td>{_fmt_probability(component_probability(component, goal))}</td></tr>"
        for goal in GOAL_ORDER
    )
    meta_html = f'<div class="rbd-card-meta">{escape(meta)}</div>' if meta else ""
    return f"""
    <div class="rbd-card rbd-card-compact rbd-tech-probability-card">
        <div class="rbd-card-title">
            <div>{escape(title)}</div>
            {meta_html}
        </div>
        <table>
            <thead><tr><th>Schutzziel</th><th>Probability</th></tr></thead>
            <tbody>{rows}</tbody>
        </table>
    </div>
    """


def process_model_preview_html(
    *,
    process_id: str,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> str:
    """Kompakte Strukturvorschau des aktuell modellierten Prozess-RBDs."""
    entries = _ordered_process_entries(process_id, direct_usages, blocks)
    items: list[str] = [_terminal("Start")]

    if not entries:
        items.extend(
            [
                _connector(),
                (
                    '<div class="rbd-preview-empty">'
                    '<strong>Noch keine Bausteine</strong>'
                    '<span>Füge unten einen direkten technischen Baustein oder einen Z-Block hinzu.</span>'
                    "</div>"
                ),
                _connector(),
                _terminal("Ende"),
            ]
        )
        return (
            '<div class="rbd-model-preview-scroll">'
            '<div class="rbd-model-preview-flow">'
            + "".join(items)
            + "</div></div>"
        )

    for entry_type, entry_id in entries:
        items.append(_connector())

        if entry_type == "direct":
            usage_rows = direct_usages.loc[
                direct_usages["usage_id"].astype(str) == str(entry_id)
            ]
            if usage_rows.empty:
                continue

            usage = usage_rows.iloc[0]
            component_id = str(usage["component_id"])
            component_rows = components.loc[
                components["component_id"].astype(str) == component_id
            ]
            component_name = (
                str(component_rows.iloc[0]["name"])
                if not component_rows.empty
                else component_id
            )

            items.append(
                f"""
                <div class="rbd-preview-node">
                    <div class="rbd-preview-type">Direkt · {escape(str(entry_id))}</div>
                    <strong>{escape(component_id)} · {escape(component_name)}</strong>
                </div>
                """
            )
            continue

        block_rows = blocks.loc[
            blocks["block_id"].astype(str) == str(entry_id)
        ]
        if block_rows.empty:
            continue

        block = block_rows.iloc[0]
        block_id = str(block["block_id"])
        block_type = str(block["block_type"])
        type_label = "Gewichtet" if block_type == "weighted" else "Redundanz"

        members = block_members.loc[
            block_members["block_id"].astype(str) == block_id
        ].copy()

        member_html: list[str] = []
        for _, member in members.iterrows():
            component_id = str(member["component_id"])
            component_rows = components.loc[
                components["component_id"].astype(str) == component_id
            ]
            component_name = (
                str(component_rows.iloc[0]["name"])
                if not component_rows.empty
                else component_id
            )

            weight = ""
            if block_type == "weighted" and pd.notna(member.get("weight")):
                weight = f" · {float(member['weight']) * 100:.0f} %"

            member_html.append(
                f'<span>{escape(component_id)} · {escape(component_name)}'
                f'{escape(weight)}</span>'
            )

        items.append(
            f"""
            <div class="rbd-preview-block">
                <div class="rbd-preview-block-head">
                    <div class="rbd-preview-type">{escape(type_label)}</div>
                    <strong>{escape(block_id)} · {escape(str(block["name"]))}</strong>
                </div>
                <div class="rbd-preview-members">
                    {''.join(member_html)}
                </div>
                <div class="rbd-preview-result">Ergebnis · {escape(block_id)}</div>
            </div>
            """
        )

    items.extend([_connector(), _terminal("Ende")])

    return (
        '<div class="rbd-model-preview-scroll">'
        '<div class="rbd-model-preview-flow">'
        + "".join(items)
        + "</div></div>"
    )


def process_detail_html(
    *,
    process_id: str,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
    detail_registry: dict[str, dict] | None = None,
    process_name: str = "",
) -> str:
    """Erzeugt die HTML-Darstellung für Prozess detail."""
    entries = _ordered_process_entries(process_id, direct_usages, blocks)
    items: list[str] = [_terminal("Start")]

    for entry_type, entry_id in entries:
        items.append(_connector())

        if entry_type == "direct":
            usage_rows = direct_usages.loc[
                direct_usages["usage_id"].astype(str) == entry_id
            ]
            if not usage_rows.empty:
                items.append(
                    _direct_card(
                        usage_rows.iloc[0],
                        components,
                        detail_registry=detail_registry,
                        process_name=process_name,
                    )
                )
        else:
            block_rows = blocks.loc[
                blocks["block_id"].astype(str) == entry_id
            ]
            if not block_rows.empty:
                items.append(
                    _block_group(
                        block_rows.iloc[0],
                        components,
                        blocks,
                        block_members,
                        detail_registry=detail_registry,
                        process_name=process_name,
                    )
                )

    items.extend([_connector(), _terminal("Ende")])
    return (
        '<div class="rbd-native-scroll">'
        '<div class="rbd-native rbd-native-flow rbd-native-detail">'
        + "".join(items)
        + "</div></div>"
    )


def _ordered_process_entries(
    process_id: str,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
) -> list[tuple[str, str]]:
    """Liefert die Prozessschritte in ihrer fachlichen Reihenfolge."""
    rows: list[dict] = []

    for _, usage in direct_usages.loc[
        direct_usages["process_id"].astype(str) == str(process_id)
    ].iterrows():
        rows.append(
            {
                "type": "direct",
                "id": str(usage["usage_id"]),
                "order": _safe_order(usage.get("sequence_order")),
            }
        )

    for _, block in blocks.loc[
        blocks["process_id"].astype(str) == str(process_id)
    ].iterrows():
        rows.append(
            {
                "type": "block",
                "id": str(block["block_id"]),
                "order": _safe_order(block.get("sequence_order")),
            }
        )

    rows.sort(key=lambda item: (item["order"], item["type"], item["id"]))
    return [(item["type"], item["id"]) for item in rows]


def _direct_card(
    usage: pd.Series,
    components: pd.DataFrame,
    *,
    detail_registry: dict[str, dict] | None = None,
    process_name: str = "",
) -> str:
    """Erzeugt die HTML-Karte für eine direkt verwendete Komponente."""
    component_id = str(usage["component_id"])
    component_rows = components.loc[
        components["component_id"].astype(str) == component_id
    ]
    if component_rows.empty:
        return ""

    component = component_rows.iloc[0]
    values = calculate_direct_usage(usage, components)

    detail_key = None
    if detail_registry is not None:
        detail_key = f"direct:{str(usage['usage_id'])}"
        detail_registry[detail_key] = _detail_payload(
            kind="Technischer Baustein",
            title=f"{component_id} · {str(component['name'])}",
            subtitle=f"Direkte Verwendung in {str(usage['process_id'])} · {process_name}",
            values=values,
            meta=[
                ("Usage-ID", str(usage["usage_id"])),
                ("RBD-Position", str(_safe_order(usage.get("sequence_order")))),
                ("Probability-Quelle", "Technische Zerlegung" if str(component.get("probability_mode", "direct")) == "derived" else "Direkte Eingabe"),
                *(([]) if str(component.get("probability_mode", "direct")) == "derived" else [
                    ("λ", _fmt_rate(component.get("failure_rate"))),
                    ("μ", _fmt_rate(component.get("repair_rate"))),
                ]),
                ("P_Av", _fmt_probability(component_probability(component, "A"))),
                ("P_Conf", _fmt_probability(component_probability(component, "C"))),
                ("P_Int", _fmt_probability(component_probability(component, "I"))),
                ("P_Au", _fmt_probability(component_probability(component, "Au"))),
            ],
            edit={
                "view": "Modellierung",
                "process": str(usage["process_id"]),
                "element_type": "direct",
                "element_id": str(usage["usage_id"]),
            },
        )

    return _value_card(
        f"{component_id} · {str(component['name'])}",
        values,
        meta="Direkt",
        detail_key=detail_key,
    )


def _block_group(
    block: pd.Series,
    components: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
    *,
    detail_registry: dict[str, dict] | None = None,
    process_name: str = "",
) -> str:
    """Erzeugt die HTML-Gruppe eines Zwischenblocks mit seinen Mitgliedern."""
    block_id = str(block["block_id"])
    block_type = str(block["block_type"])
    block_name = str(block["name"])
    members = block_members.loc[
        block_members["block_id"].astype(str) == block_id
    ].copy()

    member_cards: list[str] = []
    member_labels: list[str] = []

    for _, member in members.iterrows():
        component_id = str(member["component_id"])
        component_rows = components.loc[
            components["component_id"].astype(str) == component_id
        ]
        if component_rows.empty:
            continue

        component = component_rows.iloc[0]
        values = _member_values(member, component)
        meta = "Blockmitglied"

        weight_text = None
        if block_type == "weighted" and pd.notna(member.get("weight")):
            weight_text = _fmt_probability(float(member["weight"]))
            meta += f" · Gewicht {weight_text}"

        member_labels.append(
            f"{component_id} · {str(component['name'])}"
            + (f" ({weight_text})" if weight_text else "")
        )

        detail_key = None
        if detail_registry is not None:
            detail_key = f"member:{block_id}:{component_id}"
            detail_meta = [
                ("Z-Block", f"{block_id} · {block_name}"),
                ("Prozess", f"{str(block['process_id'])} · {process_name}"),
                ("Technischer Baustein", component_id),
            ]
            if weight_text:
                detail_meta.append(("Gewicht", weight_text))
            detail_meta.extend(
                [
                    ("Probability-Quelle", "Technische Zerlegung" if str(component.get("probability_mode", "direct")) == "derived" else "Direkte Eingabe"),
                    ("P_Av", _fmt_probability(component_probability(component, "A"))),
                    ("P_Conf", _fmt_probability(component_probability(component, "C"))),
                    ("P_Int", _fmt_probability(component_probability(component, "I"))),
                    ("P_Au", _fmt_probability(component_probability(component, "Au"))),
                ]
            )

            detail_registry[detail_key] = _detail_payload(
                kind="Z-Block-Mitglied",
                title=f"{component_id} · {str(component['name'])}",
                subtitle=f"Mitglied von {block_id} · {block_name}",
                values=values,
                meta=detail_meta,
                edit={
                    "view": "Modellierung",
                    "process": str(block["process_id"]),
                    "element_type": "block",
                    "element_id": block_id,
                },
            )

        member_cards.append(
            _value_card(
                f"{component_id} · {str(component['name'])}",
                values,
                meta=meta,
                compact=True,
                detail_key=detail_key,
            )
        )

    result = calculate_block(block_id, components, blocks, block_members)
    type_label = "Gewichteter Anteil" if block_type == "weighted" else "Redundanz"

    block_detail_key = None
    if detail_registry is not None:
        block_detail_key = f"block:{block_id}"
        detail_registry[block_detail_key] = _detail_payload(
            kind="Z-Block",
            title=f"{block_id} · {block_name}",
            subtitle=f"{type_label} in {str(block['process_id'])} · {process_name}",
            values=result,
            meta=[
                ("Blocktyp", type_label),
                ("RBD-Position", str(_safe_order(block.get("sequence_order")))),
                ("Mitglieder", " · ".join(member_labels) if member_labels else "–"),
            ],
            edit={
                "view": "Modellierung",
                "process": str(block["process_id"]),
                "element_type": "block",
                "element_id": block_id,
            },
        )

    return f"""
    <div class="rbd-block">
        <div
            class="rbd-block-head rbd-click-target"
            data-rbd-detail="{escape(block_detail_key or '')}"
            role="button"
            tabindex="0"
            aria-label="Details zu {escape(block_id)} öffnen"
        >
            <div>
                <strong>{escape(block_id)} · {escape(block_name)}</strong>
                <span>{escape(type_label)} · klicken für Details</span>
            </div>
        </div>

        <div class="rbd-block-members">{''.join(member_cards)}</div>

        <div class="rbd-block-result-static">
            <div class="rbd-block-result-label">Berechneter Z-Block</div>
            {_value_card(
                f"{block_id} · {block_name}",
                result,
                meta="Ergebnis des Z-Blocks",
                compact=True,
                detail_key=block_detail_key,
            )}
        </div>
    </div>
    """


def _member_values(member: pd.Series, component: pd.Series) -> dict[str, dict[str, float]]:
    """Verarbeitet Werte eines Blockmitglieds."""
    values: dict[str, dict[str, float]] = {}
    for goal, (probability_column, impact_column) in GOALS.items():
        probability = float(component[probability_column])
        impact = float(member[impact_column])
        values[goal] = {
            "probability": probability,
            "impact": impact,
            "risk": impact * probability,
        }
    return values


def _value_card(
    title: str,
    values: dict[str, dict[str, float]],
    *,
    meta: str = "",
    compact: bool = False,
    detail_key: str | None = None,
) -> str:
    """Erzeugt eine HTML-Karte mit den berechneten Schutzzielwerten."""
    rows: list[str] = []

    for goal in GOAL_ORDER:
        entry = values.get(goal, {"impact": 0.0, "probability": 0.0, "risk": 0.0})
        rows.append(
            f"""
            <tr>
                <th>{escape(GOAL_SHORT_LABELS[goal])}</th>
                <td>{_fmt_number(float(entry['impact']))}</td>
                <td>{_fmt_probability(float(entry['probability']))}</td>
                <td>{_fmt_number(float(entry['risk']))}</td>
            </tr>
            """
        )

    compact_class = " rbd-card-compact" if compact else ""
    clickable_class = " rbd-click-target" if detail_key else ""
    detail_attr = (
        f' data-rbd-detail="{escape(detail_key)}" role="button" tabindex="0" '
        f'aria-label="Details zu {escape(title)} öffnen"'
        if detail_key
        else ""
    )
    meta_html = f'<div class="rbd-card-meta">{escape(meta)}</div>' if meta else ""

    return f"""
    <div class="rbd-card{compact_class}{clickable_class}"{detail_attr}>
        <div class="rbd-card-title">
            <div>{escape(title)}</div>
            {meta_html}
        </div>
        <table>
            <thead>
                <tr><th>Schutzziel</th><th>Impact</th><th>Probability</th><th>Risikowert</th></tr>
            </thead>
            <tbody>{''.join(rows)}</tbody>
        </table>
    </div>
    """


def _terminal(label: str) -> str:
    """Erzeugt den Start- oder Endpunkt einer RBD-Darstellung."""
    return f"""
    <div class="rbd-terminal-wrap" title="{escape(label)}">
        <div class="rbd-terminal"></div>
        <span>{escape(label)}</span>
    </div>
    """


def _connector() -> str:
    """Erzeugt eine Verbindung zwischen zwei Elementen der RBD-Darstellung."""
    return """
    <div class="rbd-connector" aria-hidden="true">
        <div class="rbd-connector-line"></div>
        <div class="rbd-connector-arrow">›</div>
    </div>
    """


def _rows_to_values(rows: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Bereitet to Werte aus Tabellenzeilen auf."""
    values: dict[str, dict[str, float]] = {}
    for _, row in rows.iterrows():
        values[str(row["goal"])] = {
            "impact": float(row["impact"]),
            "probability": float(row["probability"]),
            "risk": float(row["risk"]),
        }
    return values


def _detail_payload(
    *,
    kind: str,
    title: str,
    subtitle: str,
    values: dict[str, dict[str, float]],
    meta: list[tuple[str, str]],
    edit: dict[str, str] | None = None,
) -> dict:
    """Bereitet Detaildaten eines RBD-Elements für die Oberfläche auf."""
    goals: list[dict[str, str]] = []
    for goal in GOAL_ORDER:
        entry = values.get(goal, {"impact": 0.0, "probability": 0.0, "risk": 0.0})
        goals.append(
            {
                "label": GOAL_LABELS[goal],
                "impact": _fmt_number(float(entry["impact"])),
                "probability": _fmt_probability(float(entry["probability"])),
                "risk": _fmt_number(float(entry["risk"])),
            }
        )

    return {
        "kind": kind,
        "title": title,
        "subtitle": subtitle,
        "meta": [[str(label), str(value)] for label, value in meta],
        "goals": goals,
        "edit": edit,
    }


def _safe_json(value: dict) -> str:
    """Bereitet JSON für eine sichere Verwendung vor."""
    raw = json.dumps(value, ensure_ascii=True)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _safe_order(value) -> int:
    """Bereitet Reihenfolge für eine sichere Verwendung vor."""
    try:
        if pd.isna(value):
            return 999999
        return int(value)
    except (TypeError, ValueError):
        return 999999


def _fmt_number(value: float) -> str:
    """Formatiert einen Zahlenwert für die Ausgabe."""
    if pd.isna(value):
        return "nicht ableitbar"
    formatted = f"{value:,.2f}"
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def _fmt_probability(value: float) -> str:
    """Formatiert eine Wahrscheinlichkeit für die Ausgabe."""
    return f"{value * 100:.3f} %".replace(".", ",")


def _fmt_rate(value) -> str:
    """Formatiert Rate für die Ausgabe."""
    try:
        return f"{float(value):.8f} 1/h".replace(".", ",")
    except (TypeError, ValueError):
        return "–"
