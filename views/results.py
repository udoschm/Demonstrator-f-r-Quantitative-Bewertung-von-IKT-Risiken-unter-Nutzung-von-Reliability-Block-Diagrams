"""Berechnet und zeigt die schutzzielspezifischen Ergebnisse, Diagramme und Rechenschritte des aktuellen Modells.

Autor: Udo Schmidt
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.calculation_trace import (
    GOALS as TRACE_GOALS,
    block_trace,
    business_trace,
    process_trace,
    technical_decomposition_trace,
)
from core.engine import (
    calculate_block,
    calculate_business_contributions,
    calculate_business_results,
    calculate_direct_usage,
    calculate_process_contributions,
    calculate_process_results,
    component_probability,
)
from core.charts import (
    business_risk_horizontal_figure,
    process_risk_heatmap_figure,
    process_risk_treemap_figure,
)
from core.dashboard import total_risk, process_total_risks
from core.management_pdf import export_management_summary_pdf
from core.export_signature import model_signature
from core.project_io import safe_project_filename
from core.process_visuals import process_risk_chain_html
from core.technical import (
    technical_decomposition_postorder,
    technical_descendant_ids,
    technical_relation_label,
)


GOAL_LABELS = {
    "A": "Av – Availability",
    "C": "Conf – Confidentiality",
    "I": "Int – Integrity",
    "Au": "Au – Authenticity",
}


# Die Ergebnisansicht bündelt Dashboard, Prozesswerte und Rechenschritte.
def render_results() -> None:
    """Zeigt Ergebnisse in der Streamlit-Oberfläche an."""
    from core.ui import page_header

    page_header(
        "Ergebnisse",
        "Business- und Prozesswerte im Überblick.",
        "Auswertung",
    )

    if not _has_modeling():
        st.info("Erstelle zuerst mindestens eine Modellierung.")
        return

    try:
        with st.spinner("Ergebnisse werden berechnet ..."):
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
        st.error(
            "Die Modellierung kann noch nicht vollständig berechnet werden: "
            f"{exc}"
        )
        return

    _render_dashboard(
        business=business,
        processes=processes,
        business_contributions=business_contributions,
    )

    st.divider()
    _render_business_results_compact(
        business,
        business_contributions,
    )

    st.divider()
    _render_risk_treemap(
        business,
        processes,
    )

    st.divider()
    _render_process_overview_compact(processes)

    st.divider()
    _render_process_visuals(processes)



def _render_dashboard(
    *,
    business: pd.DataFrame,
    processes: pd.DataFrame,
    business_contributions: pd.DataFrame,
) -> None:
    """Zeigt das Dashboard in der Streamlit-Oberfläche an."""
    heading_col, export_col = st.columns(
        [3.2, 1.25],
        vertical_alignment="bottom",
    )
    with heading_col:
        st.markdown("## Management-Übersicht")

    with export_col:
        signature = model_signature(
            st.session_state.business_name,
            st.session_state.components,
            st.session_state.processes,
            st.session_state.direct_usages,
            st.session_state.blocks,
            st.session_state.block_members,
        )
        if st.session_state.get("management_pdf_signature") != signature:
            st.session_state.pop("management_pdf_data", None)
            st.session_state.pop("management_pdf_signature", None)

        if "management_pdf_data" not in st.session_state:
            if st.button(
                "Management PDF erstellen",
                width="stretch",
                key="create_management_summary_pdf",
            ):
                try:
                    with st.spinner("Management Summary wird erstellt ..."):
                        management_pdf = export_management_summary_pdf(
                            business_name=st.session_state.business_name,
                            business=business,
                            processes=processes,
                            business_contributions=business_contributions,
                            components=st.session_state.components,
                            direct_usages=st.session_state.direct_usages,
                            blocks=st.session_state.blocks,
                            block_members=st.session_state.block_members,
                        )
                except Exception as exc:
                    st.warning(f"PDF-Export nicht möglich: {exc}")
                else:
                    st.session_state.management_pdf_data = management_pdf
                    st.session_state.management_pdf_signature = signature
                    st.rerun()
        else:
            st.download_button(
                "Management Summary herunterladen",
                data=st.session_state.management_pdf_data,
                file_name=safe_project_filename(
                    (
                        f"{st.session_state.business_name or 'Projekt'}"
                        "_Management_Summary"
                    ),
                    "pdf",
                ),
                mime="application/pdf",
                width="stretch",
                key="download_management_summary_pdf",
            )

    c1, c2, c3, c4 = st.columns(4)
    columns = [c1, c2, c3, c4]
    for column, goal in zip(columns, GOAL_LABELS):
        rows = business.loc[business["goal"].astype(str) == goal]
        value = float(rows.iloc[0]["risk"]) if not rows.empty else 0.0
        column.metric(
            f"Risikowert {GOAL_LABELS[goal].split(' – ')[0]}",
            _format_currency(value),
            help=GOAL_LABELS[goal],
        )

    st.metric(
        "Gesamtrisikowert pro Jahr",
        _format_currency(total_risk(business)),
    )


def _render_business_results_compact(
    business: pd.DataFrame,
    business_contributions: pd.DataFrame,
) -> None:
    """Zeigt die Business-Ergebnisse kompakt nach Schutzzielen an."""
    st.markdown("## Businesswerte")
    st.caption(
        "Aggregierte Probability-, Impact- und Risikowerte je Schutzziel."
    )

    chart_col, table_col = st.columns([1.05, 0.95], gap="large")

    with chart_col:
        st.plotly_chart(
            business_risk_horizontal_figure(business),
            width="stretch",
            theme="streamlit",
            config={"displayModeBar": False, "responsive": True},
            key="results_business_risk_chart",
        )

    with table_col:
        _render_dashboard_goal_table(business)

    if not business_contributions.empty:
        with st.expander("Größte technische Business-Beiträge"):
            _render_top_contributions(business_contributions)



def _render_risk_treemap(
    business: pd.DataFrame,
    processes: pd.DataFrame,
) -> None:
    """Zeigt die Risiko-Treemap in der Streamlit-Oberfläche an."""
    st.markdown("## Risikowert-Treemap")
    frames: list[pd.DataFrame] = []
    process_rows = (
        processes[["process_id", "process_name"]]
        .drop_duplicates()
        .copy()
    )

    for process in process_rows.itertuples():
        process_id = str(process.process_id)
        contributions = calculate_process_contributions(
            process_id,
            st.session_state.components,
            st.session_state.direct_usages,
            st.session_state.blocks,
            st.session_state.block_members,
        )
        if contributions.empty:
            continue

        contributions = contributions.copy()
        contributions["process_name"] = str(process.process_name)
        frames.append(contributions)

    if not frames:
        st.info("Noch keine technischen Risikobeiträge vorhanden.")
        return

    process_contributions = pd.concat(
        frames,
        ignore_index=True,
    )

    with st.spinner("Risikowert-Treemap wird aufgebaut ..."):
        treemap_figure = process_risk_treemap_figure(
            business,
            processes,
            process_contributions,
            _process_order(),
        )

    st.plotly_chart(
        treemap_figure,
        width="stretch",
        theme="streamlit",
        config={
            "displayModeBar": False,
            "responsive": True,
        },
        key="results_process_risk_treemap",
    )


def _render_process_overview_compact(processes: pd.DataFrame) -> None:
    """Zeigt die kompakte Prozessübersicht in der Streamlit-Oberfläche an."""
    st.markdown("## Heat Map")
    st.plotly_chart(
        process_risk_heatmap_figure(
            processes,
            _process_order(),
        ),
        width="stretch",
        theme="streamlit",
        config={"displayModeBar": False, "responsive": True},
        key="results_process_risk_heatmap",
    )


def _render_dashboard_goal_table(business: pd.DataFrame) -> None:
    """Zeigt die Schutzziel-Tabelle des Dashboards in der Streamlit-Oberfläche an."""
    display = business.copy()
    display["Schutzziel"] = display["goal"].map(
        {
            "A": "Av – Availability",
            "C": "Conf – Confidentiality",
            "I": "Int – Integrity",
            "Au": "Au – Authenticity",
        }
    )
    display["P Eintritt"] = display["probability"].map(_format_probability)
    display["Impact aggregiert"] = display["impact"].map(_format_currency)
    display["Risikowert"] = display["risk"].map(_format_currency)

    display = pd.concat(
        [display, pd.DataFrame([{
            "Schutzziel": "Gesamtrisikowert pro Jahr",
            "P Eintritt": "–",
            "Impact aggregiert": "–",
            "Risikowert": _format_currency(total_risk(business)),
        }])],
        ignore_index=True,
    )

    st.dataframe(
        display[
            ["Schutzziel", "P Eintritt", "Impact aggregiert", "Risikowert"]
        ],
        hide_index=True,
        width="stretch",
    )


def _render_top_contributions(
    business_contributions: pd.DataFrame,
) -> None:
    """Zeigt die größten Risikobeiträge in der Streamlit-Oberfläche an."""
    if business_contributions.empty:
        st.info("Noch keine Business-Beiträge vorhanden.")
        return

    ranked = business_contributions.copy()
    ranked["Baustein"] = (
        ranked["element_id"].astype(str)
        + " · "
        + ranked["element_name"].astype(str)
    )
    ranked["Schutzziel"] = ranked["goal"].map(GOAL_LABELS)
    ranked = ranked.nlargest(6, "risk").copy()
    ranked["Risikobeitrag"] = ranked["risk"].map(_format_currency)

    st.dataframe(
        ranked[["Baustein", "Schutzziel", "Risikobeitrag"]],
        hide_index=True,
        width="stretch",
    )


def _render_process_visuals(processes: pd.DataFrame) -> None:
    """Zeigt die Prozessvisualisierung in der Streamlit-Oberfläche an."""
    if processes.empty:
        st.info("Noch keine Prozesswerte vorhanden.")
        return

    st.markdown("## Prozessdetails")
    process_totals = process_total_risks(processes)
    st.markdown("#### Gesamtrisikowert je Prozessschritt")
    st.dataframe(
        pd.DataFrame({
            "Prozess": process_totals["process_id"] + " · " + process_totals["process_name"],
            "Gesamtrisikowert pro Jahr": process_totals["total_risk"].map(_format_currency),
        }),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Je Schutzziel werden die Prozesskette und die stärksten "
        "technischen Risikobeiträge gezeigt."
    )

    process_order = _process_order()

    process_rows = (
        processes[["process_id", "process_name"]]
        .drop_duplicates()
        .copy()
    )
    process_names = dict(
        zip(
            process_rows["process_id"].astype(str),
            process_rows["process_name"].astype(str),
        )
    )

    ordered_available = [
        process_id
        for process_id in process_order
        if process_id in process_names
    ]
    if not ordered_available:
        ordered_available = list(process_names)

    for goal_index, goal in enumerate(GOAL_LABELS):
        if goal_index > 0:
            st.html(
                '<div class="results-goal-divider"></div>',
                width="stretch",
            )

        st.markdown(f"### {GOAL_LABELS[goal]}")
        st.markdown("#### Prozesskette")

        st.html(
            process_risk_chain_html(
                processes,
                goal,
                process_order,
            ),
            width="stretch",
        )

        summary_rows = []
        detail_rows = []

        for process_id in ordered_available:
            process_name = process_names[process_id]

            process_contributions = calculate_process_contributions(
                process_id,
                st.session_state.components,
                st.session_state.direct_usages,
                st.session_state.blocks,
                st.session_state.block_members,
            )
            process_contributions = process_contributions.loc[
                process_contributions["goal"] == goal
            ].copy()

            result_row = processes.loc[
                (processes["process_id"].astype(str) == process_id)
                & (processes["goal"] == goal)
            ]

            if result_row.empty:
                continue

            row = result_row.iloc[0]
            risk = float(row["risk"])

            strongest_name = "–"
            strongest_risk = 0.0
            strongest_share = 0.0

            if not process_contributions.empty:
                strongest = process_contributions.loc[
                    process_contributions["risk"].astype(float).idxmax()
                ]
                strongest_name = (
                    f"{strongest['element_id']} · "
                    f"{strongest['element_name']}"
                )
                strongest_risk = float(strongest["risk"])
                strongest_share = (
                    strongest_risk / risk
                    if risk > 0
                    else 0.0
                )

                for contribution in process_contributions.itertuples():
                    detail_rows.append(
                        {
                            "Prozess": f"{process_id} · {process_name}",
                            "Typ": contribution.element_type,
                            "Baustein": (
                                f"{contribution.element_id} · "
                                f"{contribution.element_name}"
                            ),
                            "Risikowert": _format_currency(
                                float(contribution.risk)
                            ),
                        }
                    )

            summary_rows.append(
                {
                    "Prozess": f"{process_id} · {process_name}",
                    "Risikowert": _format_currency(risk),
                    "Stärkster Beitrag": strongest_name,
                    "Beitrag": _format_currency(strongest_risk),
                    "Anteil": _format_probability(strongest_share),
                }
            )

        if summary_rows:
            st.dataframe(
                pd.DataFrame(summary_rows),
                hide_index=True,
                width="stretch",
            )

        if detail_rows:
            with st.expander("Alle technischen Beiträge"):
                st.dataframe(
                    pd.DataFrame(detail_rows),
                    hide_index=True,
                    width="stretch",
                )



def _process_order() -> list[str]:
    """Verarbeitet Reihenfolge."""
    if st.session_state.processes.empty:
        return []

    return (
        st.session_state.processes
        .sort_values("sort_order")["process_id"]
        .astype(str)
        .tolist()
    )


# Die Berechnungsdarstellung folgt dem Bottom-up-Weg von Komponenten bis zum Businessobjekt.
def _render_calculations(
    business: pd.DataFrame,
    business_contributions: pd.DataFrame,
    processes: pd.DataFrame,
    *,
    show_intro: bool = True,
) -> None:
    """Zeigt die Berechnungen in der Streamlit-Oberfläche an."""
    if show_intro:
        st.markdown("### Berechnungen")
        st.caption(
            "Bottom-up vom technischen Eingangswert bis zum Business-Ergebnis. "
            "Gleiche Formeln werden nur einmal erklärt; die konkreten Zahlen bleiben sichtbar."
        )

    st.html(
        """
        <nav class="calc-jump-nav" aria-label="Sprungnavigation Berechnungen">
            <a href="#calc-inputs"><span>01</span>Eingaben</a>
            <a href="#calc-detail"><span>02</span>Detailebene</a>
            <a href="#calc-technical"><span>03</span>Bausteine</a>
            <a href="#calc-processes"><span>04</span>Prozesswerte</a>
            <a href="#calc-business"><span>05</span>Business</a>
            <a href="#calc-result"><span>06</span>Ergebnis</a>
        </nav>
        """,
        width="stretch",
    )

    if "calculation_sections_expanded" not in st.session_state:
        st.session_state.calculation_sections_expanded = False

    open_col, close_col, spacer = st.columns([1, 1, 4])
    with open_col:
        if st.button(
            "Alles aufklappen",
            width="stretch",
            key="calculation_expand_all",
        ):
            st.session_state.calculation_sections_expanded = True
    with close_col:
        if st.button(
            "Alles zuklappen",
            width="stretch",
            key="calculation_collapse_all",
        ):
            st.session_state.calculation_sections_expanded = False

    _render_calculation_formula_legend()
    _render_bottom_up_component_inputs_compact()
    _render_bottom_up_technical_decompositions_compact()
    _render_bottom_up_technical_blocks_compact()
    _render_bottom_up_process_values_compact(processes)
    _render_bottom_up_business_compact(business, business_contributions)



def _calculation_sections_expanded() -> bool:
    """Liefert den aktuellen Aufklappstatus der Berechnungsabschnitte."""
    return bool(st.session_state.get("calculation_sections_expanded", False))



def _calc_step(title: str, number: int) -> None:
    """Erzeugt einen einzelnen beschrifteten Berechnungsschritt."""
    result_class = " is-result" if title == "Ergebnis" else ""
    st.html(
        f"""
        <div class="calc-step-label{result_class}">
            {title.upper()}
        </div>
        """,
        width="stretch",
    )



def _render_four_step_result(
    *,
    formula_latex: str,
    values: pd.DataFrame | None,
    calculation_latex: str,
    result: dict[str, float] | None = None,
    result_table: pd.DataFrame | None = None,
    value_caption: str | None = None,
) -> None:
    """Zeigt Probability, Impact, Risikowert und Ergebnis in vier Rechenschritten an."""
    _calc_step("Formel", 1)
    st.latex(formula_latex)

    _calc_step("Werte", 2)
    if value_caption:
        st.caption(value_caption)
    if values is not None and not values.empty:
        st.dataframe(
            values,
            hide_index=True,
            width="stretch",
        )
    else:
        st.caption("Keine zusätzlichen Eingangswerte.")

    _calc_step("Berechnung", 3)
    st.latex(calculation_latex)

    _calc_step("Ergebnis", 4)
    if result_table is not None:
        st.dataframe(
            result_table,
            hide_index=True,
            width="stretch",
        )
    elif result is not None:
        _render_result_metrics(result)


def _calc_section_title(title: str, description: str | None = None) -> None:
    """Erzeugt den Titel eines Berechnungsabschnitts."""
    description_html = (
        f'<div class="calc-simple-section-description">{description}</div>'
        if description
        else ""
    )
    st.html(
        f"""
        <div class="calc-simple-section">
            <strong>{title}</strong>
            {description_html}
        </div>
        """,
        width="stretch",
    )


def _calc_entity_title(
    title: str,
    *,
    meta: str | None = None,
) -> None:
    """Erzeugt den Titel eines berechneten Modellelements."""
    meta_html = (
        f'<span class="calc-simple-entity-meta">{meta}</span>'
        if meta
        else ""
    )
    st.html(
        f"""
        <div class="calc-simple-entity">
            <strong>{title}</strong>
            {meta_html}
        </div>
        """,
        width="stretch",
    )


def _calc_goal_title(goal: str) -> None:
    """Erzeugt den Titel eines Schutzziels innerhalb der Berechnung."""
    st.html(
        f"""
        <div class="calc-simple-goal">
            {GOAL_LABELS[goal]}
        </div>
        """,
        width="stretch",
    )


def _render_goal_grid(render_goal) -> None:
    """Zeigt die vier Schutzziele in einer kompakten Rasterdarstellung an."""
    goal_items = list(GOAL_LABELS)
    for offset in range(0, len(goal_items), 2):
        left, right = st.columns(2, gap="large")
        for column, goal in zip((left, right), goal_items[offset:offset + 2]):
            with column:
                render_goal(goal)


def _render_calculation_formula_legend() -> None:
    """Zeigt die Legende der verwendeten Berechnungsformeln an."""
    with st.expander(
        "Alle verwendeten Formeln",
        expanded=_calculation_sections_expanded(),
    ):
        st.markdown("#### 1 · Grundlegende Berechnung")
        left, right = st.columns(2, gap="large")
        with left:
            st.markdown("**Risikowert**")
            st.latex(r"R = I \cdot P")
            st.caption("P = Probability · I = Impact · R = Risikowert")
        with right:
            st.markdown("**Rückrechnung des Impact**")
            st.latex(
                r"""
                I = \frac{R}{P}, \qquad P>0
                """
            )
            st.caption("Für P = 0 ist ein aggregierter Impact nicht aus R/P ableitbar.")

        st.markdown("#### 2 · Komponenten")
        left, right = st.columns(2, gap="large")
        with left:
            st.markdown("**Availability / Nichtverfügbarkeit**")
            st.latex(r"P_{k,\mathrm{Av}} = \frac{\lambda_k}{\lambda_k + \mu_k}")
            st.latex(
                r"\lambda_k = \text{Ausfallrate }[1/h],"
                r"\qquad "
                r"\mu_k = \text{Wiederherstellungsrate }[1/h]"
            )
        with right:
            st.markdown("**Confidentiality / Integrity / Authenticity**")
            st.latex(r"P_{k,\mathrm{Conf}},\;P_{k,\mathrm{Int}},\;P_{k,\mathrm{Au}} = \text{jährliche Eingabewerte}")
            st.markdown("**Direkte Nutzung**")
            st.latex(r"R_{k,p,s} = I_{k,p,s} \cdot P_{k,s}")

        st.markdown("#### 3 · Gewichteter Z-Block")
        st.latex(r"\sum_{i=1}^{n} w_i = 1")
        st.latex(
            r"""
            \begin{aligned}
            P_{Z,s} &= \sum_{i=1}^{n} w_i P_{i,s} \\[4pt]
            R_{Z,p,s} &= \sum_{i=1}^{n} w_i I_{i,p,s} P_{i,s}
            \end{aligned}
            """
        )
        st.latex(
            r"""
            I_{Z,p,s} = \frac{R_{Z,p,s}}{P_{Z,s}}, \qquad P_{Z,s}>0
            """
        )

        st.markdown("#### 4 · Redundanz – Availability")
        st.latex(
            r"""
            \begin{aligned}
            P_{Z,\mathrm{Av}} &= \prod_{i=1}^{n} P_{i,\mathrm{Av}} \\[4pt]
            I_{Z,p,\mathrm{Av}} &= \max_{i=1,\ldots,n}\left(I_{i,p,\mathrm{Av}}\right) \\[4pt]
            R_{Z,p,\mathrm{Av}} &= I_{Z,p,\mathrm{Av}}\cdot P_{Z,\mathrm{Av}}
            \end{aligned}
            """
        )
        st.caption(
            "Bei zwei Komponenten gilt entsprechend "
            "P_Z,Av = P_1,Av · P_2,Av."
        )

        st.markdown("#### 5 · Redundanz – Conf / Int / Au")
        st.caption(
            "Im Demonstrator gilt diese Berechnung aktuell für genau zwei "
            "redundante Komponenten."
        )
        st.latex(
            r"""
            P_{Z,s}
            =
            1-\left(1-P_{1,s}\right)\left(1-P_{2,s}\right)
            =
            P_{1,s}+P_{2,s}-P_{1,s}P_{2,s}
            """
        )
        st.latex(
            r"""
            \begin{aligned}
            R_{Z,p,s}
            &=
            I_{1,p,s}P_{1,s}\left(1-P_{2,s}\right) \\[2pt]
            &\quad+
            I_{2,p,s}\left(1-P_{1,s}\right)P_{2,s} \\[2pt]
            &\quad+
            \max\left(I_{1,p,s},I_{2,p,s}\right)P_{1,s}P_{2,s}
            \end{aligned}
            """
        )
        st.latex(
            r"""
            I_{Z,p,s} = \frac{R_{Z,p,s}}{P_{Z,s}}, \qquad P_{Z,s}>0
            """
        )

        st.markdown("#### 6 · Prozessaggregation")
        st.caption(
            "D_p bezeichnet die Menge der direkt wirksamen Bausteine "
            "des Prozessschritts p."
        )
        st.latex(
            r"""
            \begin{aligned}
            P_{p,s}
            &= 1-\prod_{d\in D_p}\left(1-P_{d,s}\right) \\[5pt]
            R_{p,s}
            &= \sum_{d\in D_p}R_{d,p,s}
            \end{aligned}
            """
        )
        st.latex(
            r"""
            I_{p,s} = \frac{R_{p,s}}{P_{p,s}}, \qquad P_{p,s}>0
            """
        )

        st.markdown("#### 7 · Businessaggregation")
        st.caption(
            "U_B bezeichnet die Menge der eindeutigen, direkt wirksamen "
            "technischen Bausteine und Z-Blöcke des Businessobjekts."
        )
        st.latex(
            r"""
            \begin{aligned}
            I_{B,j,s}
            &= \sum_{\substack{p\\j\in D_p}} I_{j,p,s} \\[5pt]
            R_{B,j,s}
            &= I_{B,j,s}\cdot P_{j,s}
            \end{aligned}
            """
        )
        st.latex(
            r"""
            \begin{aligned}
            P_{B,s}
            &= 1-\prod_{j\in U_B}\left(1-P_{j,s}\right) \\[5pt]
            R_{B,s}
            &= \sum_{j\in U_B}R_{B,j,s}
            \end{aligned}
            """
        )
        st.latex(
            r"""
            I_{B,s} = \frac{R_{B,s}}{P_{B,s}}, \qquad P_{B,s}>0
            """
        )

        st.markdown("#### 8 · Schutzzielübergreifende Aggregation")
        st.latex(
            r"R_{p,\mathrm{Ges}} = \sum_{s\in\{\mathrm{Av},\mathrm{Conf},\mathrm{Int},\mathrm{Au}\}} R_{p,s}"
        )
        st.latex(
            r"R_{B,\mathrm{Ges}} = \sum_{s\in\{\mathrm{Av},\mathrm{Conf},\mathrm{Int},\mathrm{Au}\}} R_{B,s}"
        )



def _section_anchor(anchor_id: str) -> None:
    """Erzeugt einen eindeutigen Sprunganker für einen Berechnungsabschnitt."""
    st.html(
        f'<div id="{anchor_id}" class="calc-section-anchor" aria-hidden="true"></div>'
    )


def _render_bottom_up_component_inputs_compact() -> None:
    """Zeigt die technischen Eingabewerte der Komponenten kompakt an."""
    _section_anchor("calc-inputs")
    st.divider()
    st.markdown("## 01 · Technische Eingangswerte")
    st.caption("Technische Ausgangswerte der verwendeten Komponenten.")

    component_ids = _used_component_ids()
    with st.expander(
        "Technische Eingangswerte anzeigen",
        expanded=_calculation_sections_expanded(),
    ):
        st.caption(
            "Nur tatsächlich verwendete Komponenten. Direkt bewertete Komponenten nutzen für Availability die stationäre "
            "Nichtverfügbarkeit aus λ und μ. Conf, Int und Au sind jährliche Probability-Eingaben. "
            "Bei technisch zerlegten Komponenten werden die vier Probabilities aus der Unterstruktur berechnet. "
            "Der Availability-Impact ist ein Jahresreferenzschaden bei vollständiger Nichtverfügbarkeit; "
            "die Ausfallkosten werden proportional zur Dauer angenommen."
        )

        if not component_ids:
            st.info("Keine verwendeten Komponenten vorhanden.")
            return

        process_names = _process_name_map()
        rows = []

        for component_id in component_ids:
            component = st.session_state.components.loc[
                st.session_state.components["component_id"].astype(str)
                == component_id
            ].iloc[0]

            contexts = _component_context_labels(component_id, process_names)

            is_derived = str(component.get("probability_mode", "direct")) == "derived"
            rows.append(
                {
                    "Komponente": f"{component_id} · {component['name']}",
                    "Quelle": "Technische Zerlegung" if is_derived else "Direkte Eingabe",
                    "λ [1/h]": "–" if is_derived else _format_decimal(float(component["failure_rate"])),
                    "μ [1/h]": "–" if is_derived else _format_decimal(float(component["repair_rate"])),
                    "Av": _format_probability(component_probability(component, "A")),
                    "Conf": _format_probability(component_probability(component, "C")),
                    "Int": _format_probability(component_probability(component, "I")),
                    "Au": _format_probability(component_probability(component, "Au")),
                    "Verwendung": " · ".join(contexts) if contexts else "–",
                }
            )

        st.dataframe(
            pd.DataFrame(rows),
            hide_index=True,
            width="stretch",
            column_config={
                "Komponente": st.column_config.TextColumn(width="medium"),
                "Verwendung": st.column_config.TextColumn(width="large"),
            },
        )

        if component_ids:
            direct_example_ids = [
                value
                for value in component_ids
                if str(
                    st.session_state.components.loc[
                        st.session_state.components["component_id"].astype(str) == value,
                        "probability_mode",
                    ].iloc[0]
                ) != "derived"
            ]
            if not direct_example_ids:
                st.info(
                    "Für die verwendeten Komponenten wird Availability vollständig aus technischen Zerlegungen abgeleitet. "
                    "Die λ/μ-Beispielrechnung entfällt daher an dieser Stelle."
                )
                return
            example_id = direct_example_ids[0]
            example = st.session_state.components.loc[
                st.session_state.components["component_id"].astype(str)
                == example_id
            ].iloc[0]
            example_lambda = float(example["failure_rate"])
            example_mu = float(example["repair_rate"])
            example_p = component_probability(example, "A")

            st.markdown(f"##### Beispielrechnung · {example_id} · {example['name']}")
            _calc_step("Formel", 1)
            st.latex(r"P_{k,\mathrm{Av}} = \frac{\lambda_k}{\lambda_k+\mu_k}")

            _calc_step("Werte", 2)
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "λ [1/h]": _format_decimal(example_lambda),
                            "μ [1/h]": _format_decimal(example_mu),
                        }
                    ]
                ),
                hide_index=True,
                width="stretch",
            )

            _calc_step("Berechnung", 3)
            st.latex(
                _availability_example_latex(
                    example_lambda,
                    example_mu,
                    example_p,
                )
            )

            _calc_step("Ergebnis", 4)
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Av – stationäre Nichtverfügbarkeit": _format_probability(
                                example_p
                            )
                        }
                    ]
                ),
                hide_index=True,
                width="stretch",
            )


def _component_context_labels(
    component_id: str,
    process_names: dict[str, str],
) -> list[str]:
    """Ermittelt die Prozesskontexte, in denen eine Komponente verwendet wird."""
    contexts: list[str] = []

    direct = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["component_id"].astype(str)
        == component_id
    ]
    for usage in direct.itertuples():
        process_id = str(usage.process_id)
        contexts.append(f"{process_id} direkt")

    memberships = st.session_state.block_members.loc[
        st.session_state.block_members["component_id"].astype(str)
        == component_id
    ]
    for member in memberships.itertuples():
        block_rows = st.session_state.blocks.loc[
            st.session_state.blocks["block_id"].astype(str)
            == str(member.block_id)
        ]
        if block_rows.empty:
            continue
        block = block_rows.iloc[0]
        contexts.append(f"{block['block_id']} / {block['process_id']}")

    technical_parents = st.session_state.technical_members.loc[
        st.session_state.technical_members["child_component_id"].astype(str)
        == component_id
    ]
    for member in technical_parents.itertuples():
        contexts.append(f"Unterkomponente von {member.parent_component_id}")

    # stabile Reihenfolge, aber keine doppelten Labels
    return list(dict.fromkeys(contexts))




def _render_bottom_up_technical_decompositions_compact() -> None:
    """Zeigt die Berechnung der optionalen technischen Detailebene bottom-up an."""
    _section_anchor("calc-detail")
    st.divider()
    st.markdown("## 02 · Technische Detailebene")
    st.caption(
        "Technisch zerlegte Komponenten werden von ihren Unterkomponenten nach oben berechnet. "
        "Auf dieser Ebene werden ausschließlich Probabilities bestimmt; prozessbezogene Impacts folgen erst später."
    )

    roots = _process_used_component_ids()
    ordered_parents = technical_decomposition_postorder(
        roots,
        st.session_state.technical_decompositions,
        st.session_state.technical_members,
    )

    if not ordered_parents:
        st.info("Für die verwendeten technischen Bausteine ist keine technische Zerlegung hinterlegt.")
        return

    with st.expander(
        "Technische Detailebene anzeigen",
        expanded=_calculation_sections_expanded(),
    ):
        st.caption(
            "Bei mehrstufigen Zerlegungen werden zuerst die tieferen Teilmodelle und anschließend deren übergeordnete Komponenten berechnet."
        )
        for index, component_id in enumerate(ordered_parents):
            _render_technical_decomposition_compact(component_id)
            if index < len(ordered_parents) - 1:
                st.html('<div class="calc-light-divider"></div>', width="stretch")


def _render_technical_decomposition_compact(component_id: str) -> None:
    """Zeigt die Probability-Berechnung einer technisch zerlegten Komponente."""
    trace = technical_decomposition_trace(
        component_id,
        st.session_state.components,
        st.session_state.technical_decompositions,
        st.session_state.technical_members,
    )
    relation_type = str(trace["relation_type"])
    relation_label = technical_relation_label(relation_type)

    _calc_entity_title(
        f"{trace['component_id']} · {trace['component_name']}",
        meta=f"Technische Zerlegung · {relation_label}",
    )

    _calc_step("Formel", 1)
    st.latex(_technical_decomposition_formula_latex(component_id, relation_type))

    _calc_step("Werte", 2)
    member_rows: list[dict[str, str]] = []
    for member in trace["members"]:
        child = member["trace"]
        row = {
            "Unterkomponente": f"{child['component_id']} · {child['component_name']}",
            "Quelle": (
                "Technische Zerlegung"
                if child["relation_type"] is not None
                else "Direkte Eingabe"
            ),
            "Av": _format_probability(float(child["probabilities"]["A"])),
            "Conf": _format_probability(float(child["probabilities"]["C"])),
            "Int": _format_probability(float(child["probabilities"]["I"])),
            "Au": _format_probability(float(child["probabilities"]["Au"])),
        }
        if relation_type == "weighted":
            row["Gewicht"] = _format_probability(float(member["weight"] or 0.0))
        member_rows.append(row)

    st.dataframe(pd.DataFrame(member_rows), hide_index=True, width="stretch")

    _calc_step("Berechnung", 3)
    st.latex(_technical_decomposition_calculation_latex(trace))

    _calc_step("Ergebnis", 4)
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Schutzziel": GOAL_LABELS[goal],
                    "Probability": _format_probability(float(trace["probabilities"][goal])),
                }
                for goal in GOAL_LABELS
            ]
        ),
        hide_index=True,
        width="stretch",
    )


def _technical_decomposition_formula_latex(component_id: str, relation_type: str) -> str:
    """Erzeugt die allgemeine Formel einer technischen Zerlegung."""
    parent = rf"\mathrm{{{component_id}}}"
    if relation_type == "weighted":
        return rf"P_{{{parent},s}}=\sum_{{i=1}}^n w_iP_{{i,s}}"
    if relation_type == "redundancy":
        return (
            r"\begin{aligned}"
            + rf"P_{{{parent},\mathrm{{Av}}}}&=\prod_{{i=1}}^nP_{{i,\mathrm{{Av}}}}"
            + r"\\[5pt]"
            + rf"P_{{{parent},s}}&=1-\prod_{{i=1}}^n(1-P_{{i,s}}),\quad s\in\{{\mathrm{{Conf}},\mathrm{{Int}},\mathrm{{Au}}\}}"
            + r"\end{aligned}"
        )
    return rf"P_{{{parent},s}}=1-\prod_{{i=1}}^n\left(1-P_{{i,s}}\right)"


def _technical_decomposition_calculation_latex(trace: dict[str, object]) -> str:
    """Erzeugt die numerischen Probability-Berechnungen einer technischen Zerlegung."""
    relation_type = str(trace["relation_type"])
    component_id = str(trace["component_id"])
    parent = rf"\mathrm{{{component_id}}}"
    members = list(trace["members"])
    lines: list[str] = []

    for goal in GOAL_LABELS:
        goal_tex = _latex_goal(goal)
        probabilities = [
            float(member["trace"]["probabilities"][goal])
            for member in members
        ]
        result = float(trace["probabilities"][goal])

        if relation_type == "weighted":
            terms = " + ".join(
                f"{_latex_decimal(float(member['weight']))}\\cdot{_latex_decimal(float(member['trace']['probabilities'][goal]))}"
                for member in members
            ) or "0"
            expression = terms
        elif relation_type == "redundancy" and goal == "A":
            expression = r"\cdot".join(_latex_decimal(value) for value in probabilities) or "0"
        else:
            product_terms = r"\cdot".join(
                f"(1-{_latex_decimal(value)})" for value in probabilities
            ) or "1"
            expression = f"1-{product_terms}"

        lines.append(
            f"P_{{{parent},{goal_tex}}}&={expression}"
            + r"\\[2pt]"
            + f"&={_latex_decimal(result)}={_latex_percent(result)}"
        )

    return r"\begin{aligned}" + r"\\[6pt]".join(lines) + r"\end{aligned}"


def _render_bottom_up_technical_blocks_compact() -> None:
    """Zeigt die berechneten technischen Zwischenblöcke kompakt an."""
    _section_anchor("calc-technical")
    st.divider()
    st.markdown("## 03 · Technische Bausteine")
    st.caption(
        "Hier werden ausschließlich die technischen Bausteine berechnet. "
        "Die Prozessaggregation folgt erst in Schritt 04."
    )

    ordered_processes = st.session_state.processes.sort_values("sort_order")

    for process in ordered_processes.itertuples():
        process_id = str(process.process_id)
        entries = _ordered_process_entries(process_id)

        if not entries:
            continue

        st.markdown(f"### {process_id} · {process.name}")
        st.caption(f"{len(entries)} technische Bausteine")
        with st.expander(
            "Technische Bausteine anzeigen",
            expanded=_calculation_sections_expanded(),
        ):
            for entry_index, entry in enumerate(entries):
                if entry["kind"] == "direct":
                    _render_direct_usage_compact(entry["row"])
                else:
                    _render_block_compact(str(entry["row"]["block_id"]))

                if entry_index < len(entries) - 1:
                    st.html(
                        '<div class="calc-light-divider"></div>',
                        width="stretch",
                    )


def _render_bottom_up_process_values_compact(
    processes: pd.DataFrame,
) -> None:
    """Zeigt die aggregierten Prozesswerte kompakt an."""
    _section_anchor("calc-processes")
    st.divider()
    st.markdown("## 04 · Prozesswerte")
    st.caption(
        "Die in Schritt 03 berechneten technischen Bausteine werden nun "
        "je Prozess und Schutzziel aggregiert."
    )

    ordered_processes = st.session_state.processes.sort_values("sort_order")

    for process in ordered_processes.itertuples():
        process_id = str(process.process_id)
        entries = _ordered_process_entries(process_id)

        if not entries:
            continue

        st.markdown(f"### {process_id} · {process.name}")
        with st.expander(
            "Prozessberechnung anzeigen",
            expanded=_calculation_sections_expanded(),
        ):
            _calc_section_title(
                "Eingehende technische Ergebnisse",
                "Nur die bereits berechneten Ergebnisse aus Schritt 03 werden hier weiterverwendet.",
            )
            _render_process_input_summary_compact(process_id)

            _calc_section_title("Prozessergebnis")
            _render_process_result_summary(process_id, processes)

            _calc_section_title(
                "Prozessaggregation",
                "Die technischen Ergebnisse werden zum Prozesswert zusammengeführt.",
            )
            _render_process_aggregation_compact(process_id, processes)

            _calc_section_title(
                "Schutzzielübergreifende Aggregation",
                "Addition der vier jährlichen Risikowerte des Prozessschritts.",
            )
            process_rows = processes.loc[
                processes["process_id"].astype(str) == process_id
            ]
            _render_total_risk_calculation(process_rows, f"{process_id}")


def _render_process_input_summary_compact(process_id: str) -> None:
    """Zeigt die in einen Prozess eingehenden Bausteine kompakt an."""
    rows: list[dict[str, str]] = []

    for entry in _ordered_process_entries(process_id):
        if entry["kind"] == "direct":
            usage = entry["row"]
            component_id = str(usage["component_id"])
            component_rows = st.session_state.components.loc[
                st.session_state.components["component_id"].astype(str)
                == component_id
            ]
            component_name = (
                str(component_rows.iloc[0]["name"])
                if not component_rows.empty
                else component_id
            )
            result_by_goal = calculate_direct_usage(
                usage,
                st.session_state.components,
            )
            element_id = component_id
            element_name = component_name
            element_type = "Direkt"
        else:
            block_id = str(entry["row"]["block_id"])
            block_rows = st.session_state.blocks.loc[
                st.session_state.blocks["block_id"].astype(str) == block_id
            ]
            element_id = block_id
            element_name = (
                str(block_rows.iloc[0]["name"])
                if not block_rows.empty
                else block_id
            )
            element_type = "Z-Block"
            result_by_goal = {
                goal: block_trace(
                    block_id,
                    goal,
                    st.session_state.components,
                    st.session_state.blocks,
                    st.session_state.block_members,
                )["result"]
                for goal in GOAL_LABELS
            }

        for goal in GOAL_LABELS:
            result = result_by_goal[goal]
            rows.append(
                {
                    "Baustein": f"{element_id} · {element_name}",
                    "Typ": element_type,
                    "Ziel": GOAL_LABELS[goal],
                    "Probability": _format_probability(
                        float(result["probability"])
                    ),
                    "Impact": _format_currency(float(result["impact"])),
                    "Risikowert": _format_currency(float(result["risk"])),
                }
            )

    if not rows:
        st.info("Keine technischen Ergebnisse vorhanden.")
        return

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
    )



def _render_process_result_summary(
    process_id: str,
    processes: pd.DataFrame,
) -> None:
    """Zeigt die zusammengefassten Ergebnisse eines Prozessschritts an."""
    rows = processes.loc[
        processes["process_id"].astype(str) == process_id
    ].copy()

    if rows.empty:
        return

    display = pd.DataFrame(
        [
            {
                "Kennzahl": "Probability",
                **{
                    GOAL_LABELS[goal]: _format_probability(
                        float(rows.loc[rows["goal"] == goal, "probability"].iloc[0])
                    )
                    for goal in GOAL_LABELS
                },
            },
            {
                "Kennzahl": "Impact",
                **{
                    GOAL_LABELS[goal]: _format_currency(
                        float(rows.loc[rows["goal"] == goal, "impact"].iloc[0])
                    )
                    for goal in GOAL_LABELS
                },
            },
            {
                "Kennzahl": "Risikowert",
                **{
                    GOAL_LABELS[goal]: _format_currency(
                        float(rows.loc[rows["goal"] == goal, "risk"].iloc[0])
                    )
                    for goal in GOAL_LABELS
                },
            },
        ]
    )

    st.dataframe(
        display,
        hide_index=True,
        width="stretch",
    )
    st.metric(
        "Gesamtrisikowert des Prozessschritts pro Jahr",
        _format_currency(total_risk(rows)),
    )




def _render_direct_usage_compact(usage: pd.Series) -> None:
    """Zeigt eine direkte Komponentennutzung mit ihren Rechenwerten kompakt an."""
    component_id = str(usage["component_id"])
    component_rows = st.session_state.components.loc[
        st.session_state.components["component_id"].astype(str)
        == component_id
    ]
    if component_rows.empty:
        return

    component = component_rows.iloc[0]
    result = calculate_direct_usage(
        usage,
        st.session_state.components,
    )

    _calc_entity_title(
        f"{component_id} · {component['name']}",
        meta=f"Direkt · {usage['usage_id']}",
    )

    formula = r"R_{k,p,s} = I_{k,p,s} \cdot P_{k,s}"

    value_rows = []
    calculation_rows = []
    result_rows = []

    for goal in GOAL_LABELS:
        probability = float(result[goal]["probability"])
        impact = float(result[goal]["impact"])
        risk = float(result[goal]["risk"])
        goal_tex = _latex_goal(goal)

        value_rows.append(
            {
                "Ziel": GOAL_LABELS[goal],
                "Probability": _format_probability(probability),
                "Impact": _format_currency(impact),
            }
        )
        calculation_rows.append(
            (
                f"R_{{{goal_tex}}}"
                f"&={_latex_currency(impact)}"
                f"\\cdot{_latex_decimal(probability)}"
                f"={_latex_currency(risk)}"
            )
        )
        result_rows.append(
            {
                "Ziel": GOAL_LABELS[goal],
                "Risikowert": _format_currency(risk),
            }
        )

    calculation = (
        r"\begin{aligned}"
        + r" \\[4pt] ".join(calculation_rows)
        + r"\end{aligned}"
    )

    _render_four_step_result(
        formula_latex=formula,
        values=pd.DataFrame(value_rows),
        calculation_latex=calculation,
        result_table=pd.DataFrame(result_rows),
    )



def _render_block_compact(block_id: str) -> None:
    """Zeigt die Berechnung eines Zwischenblocks in kompakter Form an."""
    block_rows = st.session_state.blocks.loc[
        st.session_state.blocks["block_id"].astype(str) == block_id
    ]
    if block_rows.empty:
        return

    block = block_rows.iloc[0]
    block_type = str(block["block_type"])

    _calc_entity_title(
        f"{block_id} · {block['name']}",
        meta=("Gewichtet" if block_type == "weighted" else "Redundanz"),
    )

    # Mitglieder einmal kompakt zeigen, statt für jedes Schutzziel zu wiederholen.
    member_rows = st.session_state.block_members.loc[
        st.session_state.block_members["block_id"].astype(str) == block_id
    ]
    member_display = []
    for member in member_rows.itertuples():
        component_rows = st.session_state.components.loc[
            st.session_state.components["component_id"].astype(str)
            == str(member.component_id)
        ]
        component_name = (
            str(component_rows.iloc[0]["name"])
            if not component_rows.empty
            else str(member.component_id)
        )
        row = {
            "Komponente": f"{member.component_id} · {component_name}",
        }
        if block_type == "weighted":
            row["Gewicht"] = f"{float(member.weight) * 100:.2f} %".replace(".", ",")
        member_display.append(row)

    _calc_step("Werte", 2)
    st.dataframe(
        pd.DataFrame(member_display),
        hide_index=True,
        width="stretch",
    )

    def render_goal(goal: str) -> None:
        """Zeigt Schutzziel in der Streamlit-Oberfläche an."""
        trace = block_trace(
            block_id,
            goal,
            st.session_state.components,
            st.session_state.blocks,
            st.session_state.block_members,
        )
        members = pd.DataFrame(trace["members"])
        result = trace["result"]

        _calc_goal_title(goal)

        _calc_step("Formel", 1)
        st.latex(_block_formula_latex(block_type, goal))

        _calc_step("Werte", 2)
        goal_values = []
        for row in members.itertuples():
            item = {
                "Komponente": f"{row.component_id} · {row.component_name}",
                "P": _format_probability(float(row.probability)),
                "Impact": _format_currency(float(row.impact)),
            }
            if block_type == "weighted":
                item["w"] = f"{float(row.weight) * 100:.2f} %".replace(".", ",")
            goal_values.append(item)
        st.dataframe(
            pd.DataFrame(goal_values),
            hide_index=True,
            width="stretch",
        )

        _calc_step("Berechnung", 3)
        st.latex(
            _compact_block_latex(
                block_type,
                goal,
                members,
                result,
            )
        )

        _calc_step("Ergebnis", 4)
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Probability": _format_probability(
                            float(result["probability"])
                        ),
                        "Impact": _format_currency(float(result["impact"])),
                        "Risikowert": _format_currency(float(result["risk"])),
                    }
                ]
            ),
            hide_index=True,
            width="stretch",
        )

    _render_goal_grid(render_goal)


def _block_formula_latex(block_type: str, goal: str) -> str:
    """Erzeugt die passende LaTeX-Formel für einen Zwischenblock."""
    goal_tex = _latex_goal(goal)

    if block_type == "weighted":
        return (
            r"\begin{aligned}"
            f"P_{{Z,{goal_tex}}}&=\\sum_{{i=1}}^n w_iP_{{i,{goal_tex}}}"
            r"\\[5pt]"
            f"R_{{Z,p,{goal_tex}}}&=\\sum_{{i=1}}^n w_iI_{{i,p,{goal_tex}}}P_{{i,{goal_tex}}}"
            r"\\[5pt]"
            f"I_{{Z,p,{goal_tex}}}&=\\frac{{R_{{Z,p,{goal_tex}}}}}{{P_{{Z,{goal_tex}}}}}"
            r"\end{aligned}"
        )

    if goal == "A":
        return (
            r"\begin{aligned}"
            r"P_{Z,\mathrm{Av}}&=\prod_{i=1}^{n}P_{i,\mathrm{Av}}"
            r"\\[5pt]"
            r"I_{Z,p,\mathrm{Av}}&=\max_i(I_{i,p,\mathrm{Av}})"
            r"\\[5pt]"
            r"R_{Z,p,\mathrm{Av}}&=I_{Z,p,\mathrm{Av}}P_{Z,\mathrm{Av}}"
            r"\end{aligned}"
        )

    return (
        r"\begin{aligned}"
        f"P_{{Z,{goal_tex}}}"
        f"&=1-(1-P_{{1,{goal_tex}}})(1-P_{{2,{goal_tex}}})"
        r"\\[5pt]"
        f"R_{{Z,p,{goal_tex}}}"
        f"&=I_{{1,p,{goal_tex}}}P_{{1,{goal_tex}}}(1-P_{{2,{goal_tex}}})"
        f"+I_{{2,p,{goal_tex}}}(1-P_{{1,{goal_tex}}})P_{{2,{goal_tex}}}"
        f"+\\max(I_{{1,p,{goal_tex}}},I_{{2,p,{goal_tex}}})"
        f"P_{{1,{goal_tex}}}P_{{2,{goal_tex}}}"
        r"\\[5pt]"
        f"I_{{Z,p,{goal_tex}}}&=\\frac{{R_{{Z,p,{goal_tex}}}}}{{P_{{Z,{goal_tex}}}}}"
        r"\end{aligned}"
    )


def _compact_block_latex(
    block_type: str,
    goal: str,
    members: pd.DataFrame,
    result: dict[str, float],
) -> str:
    """Erzeugt die kompakte LaTeX-Darstellung einer Blockberechnung."""
    goal_tex = _latex_goal(goal)

    if block_type == "weighted":
        probability_terms = " + ".join(
            (
                f"{_latex_decimal(float(row.weight))}"
                f"\\cdot{_latex_decimal(float(row.probability))}"
            )
            for row in members.itertuples()
        )
        risk_terms = " + ".join(
            (
                f"{_latex_decimal(float(row.weight))}"
                f"\\cdot{_latex_currency(float(row.impact))}"
                f"\\cdot{_latex_decimal(float(row.probability))}"
            )
            for row in members.itertuples()
        )

        return (
            r"\begin{aligned}"
            f"P_{{Z,{goal_tex}}}&={probability_terms}"
            r"\\[3pt]"
            f"&={_latex_decimal(float(result['probability']))}"
            f"={_latex_percent(float(result['probability']))}"
            r"\\[6pt]"
            f"R_{{Z,p,{goal_tex}}}&={risk_terms}"
            r"\\[3pt]"
            f"&={_latex_currency(float(result['risk']))}"
            r"\\[6pt]"
            f"I_{{Z,p,{goal_tex}}}"
            f"&=\\frac{{{_latex_currency(float(result['risk']))}}}"
            f"{{{_latex_decimal(float(result['probability']))}}}"
            r"\\[3pt]"
            f"&={_latex_currency(float(result['impact']))}"
            r"\end{aligned}"
        )

    if goal == "A":
        probabilities = members["probability"].astype(float).tolist()
        probability_terms = r"\cdot".join(
            _latex_decimal(value) for value in probabilities
        )
        max_impact = float(members["impact"].max())

        return (
            r"\begin{aligned}"
            f"P_{{Z,\\mathrm{{Av}}}}&={probability_terms}"
            r"\\[3pt]"
            f"&={_latex_decimal(float(result['probability']))}"
            f"={_latex_percent(float(result['probability']))}"
            r"\\[6pt]"
            f"I_{{Z,p,\\mathrm{{Av}}}}&=\\max_i(I_{{i,p,\\mathrm{{Av}}}})"
            f"={_latex_currency(max_impact)}"
            r"\\[6pt]"
            f"R_{{Z,p,\\mathrm{{Av}}}}&={_latex_currency(max_impact)}"
            f"\\cdot{_latex_decimal(float(result['probability']))}"
            r"\\[3pt]"
            f"&={_latex_currency(float(result['risk']))}"
            r"\end{aligned}"
        )

    if len(members) != 2:
        return (
            r"\text{Für Conf/Int/Au werden bei Redundanz genau "
            r"zwei Komponenten benötigt.}"
        )

    first = members.iloc[0]
    second = members.iloc[1]
    p1 = float(first["probability"])
    p2 = float(second["probability"])
    i1 = float(first["impact"])
    i2 = float(second["impact"])

    term1 = i1 * p1 * (1.0 - p2)
    term2 = i2 * (1.0 - p1) * p2
    term3 = max(i1, i2) * p1 * p2

    return (
        r"\begin{aligned}"
        f"P_{{Z,{goal_tex}}}"
        f"&=1-(1-{_latex_decimal(p1)})(1-{_latex_decimal(p2)})"
        r"\\[3pt]"
        f"&={_latex_decimal(float(result['probability']))}"
        f"={_latex_percent(float(result['probability']))}"
        r"\\[6pt]"
        f"R_{{Z,p,{goal_tex}}}"
        f"&={_latex_currency(term1)}"
        f"+{_latex_currency(term2)}"
        f"+{_latex_currency(term3)}"
        r"\\[3pt]"
        f"&={_latex_currency(float(result['risk']))}"
        r"\\[6pt]"
        f"I_{{Z,p,{goal_tex}}}"
        f"&=\\frac{{{_latex_currency(float(result['risk']))}}}"
        f"{{{_latex_decimal(float(result['probability']))}}}"
        r"\\[3pt]"
        f"&={_latex_currency(float(result['impact']))}"
        r"\end{aligned}"
    )





def _render_process_aggregation_compact(
    process_id: str,
    processes: pd.DataFrame,
) -> None:
    """Zeigt die Aggregation der Bausteine zu einem Prozesswert kompakt an."""
    def render_goal(goal: str) -> None:
        """Zeigt Schutzziel in der Streamlit-Oberfläche an."""
        trace = process_trace(
            process_id,
            goal,
            st.session_state.components,
            st.session_state.direct_usages,
            st.session_state.blocks,
            st.session_state.block_members,
        )
        contributions = _ordered_process_contributions(
            process_id,
            trace["contributions"],
        )

        result_rows = processes.loc[
            (processes["process_id"].astype(str) == process_id)
            & (processes["goal"] == goal)
        ]
        if result_rows.empty:
            return

        result = {
            "probability": float(result_rows.iloc[0]["probability"]),
            "impact": float(result_rows.iloc[0]["impact"]),
            "risk": float(result_rows.iloc[0]["risk"]),
        }

        goal_tex = _latex_goal(goal)
        formula = (
            r"\begin{aligned}"
            f"P_{{{process_id},{goal_tex}}}"
            r"&=1-\prod_{d\in D_p}(1-P_{d,s})"
            r"\\[5pt]"
            f"R_{{{process_id},{goal_tex}}}"
            r"&=\sum_{d\in D_p}R_{d,p,s}"
            r"\\[5pt]"
            f"I_{{{process_id},{goal_tex}}}"
            f"&=\\frac{{R_{{{process_id},{goal_tex}}}}}"
            f"{{P_{{{process_id},{goal_tex}}}}}"
            r"\end{aligned}"
        )

        values = pd.DataFrame(
            [
                {
                    "Baustein": f"{row.element_id} · {row.element_name}",
                    "P": _format_probability(float(row.probability)),
                    "Risikowert": _format_currency(float(row.risk)),
                }
                for row in contributions.itertuples()
            ]
        )

        probabilities = contributions["probability"].astype(float).tolist()
        risks = contributions["risk"].astype(float).tolist()

        p_terms = r"\cdot".join(
            f"(1-{_latex_decimal(value)})"
            for value in probabilities
        ) or "1"
        r_terms = " + ".join(
            _latex_currency(value)
            for value in risks
        ) or "0"

        calculation = (
            r"\begin{aligned}"
            f"P_{{{process_id},{goal_tex}}}&=1-{p_terms}"
            r"\\[3pt]"
            f"&={_latex_decimal(result['probability'])}"
            f"={_latex_percent(result['probability'])}"
            r"\\[6pt]"
            f"R_{{{process_id},{goal_tex}}}&={r_terms}"
            r"\\[3pt]"
            f"&={_latex_currency(result['risk'])}"
            r"\\[6pt]"
            f"I_{{{process_id},{goal_tex}}}"
            f"&=\\frac{{{_latex_currency(result['risk'])}}}"
            f"{{{_latex_decimal(result['probability'])}}}"
            r"\\[3pt]"
            f"&={_latex_currency(result['impact'])}"
            r"\end{aligned}"
        )

        _calc_goal_title(goal)
        st.caption("Direkt wirksame technische Elemente des Prozessschritts")
        _render_four_step_result(
            formula_latex=formula,
            values=values,
            calculation_latex=calculation,
            result_table=pd.DataFrame(
                [
                    {
                        "Probability": _format_probability(result["probability"]),
                        "Impact": _format_currency(result["impact"]),
                        "Risikowert": _format_currency(result["risk"]),
                    }
                ]
            ),
        )

    _render_goal_grid(render_goal)



def _render_bottom_up_business_compact(
    business: pd.DataFrame,
    business_contributions: pd.DataFrame,
) -> None:
    """Zeigt die Bottom-up-Aggregation auf Business-Ebene kompakt an."""
    _section_anchor("calc-business")
    st.divider()
    st.markdown("## 05 · Businessaggregation")
    st.caption("Zusammenführung der eindeutigen technischen Bausteine auf Business-Ebene.")

    with st.expander(
        "Businessaggregation anzeigen",
        expanded=_calculation_sections_expanded(),
    ):
        st.caption(
            "Direkte Komponenten werden über ihre prozessbezogenen Impacts zusammengeführt. "
            "Ihre Probability wird auf Businessobjektebene nur einmal berücksichtigt. "
            "Berechnete Z-Blöcke gehen als eigenständige technische Elemente ein."
        )

        _calc_section_title("Business-Eingänge")
        _render_direct_business_contexts_compact()
        _render_business_block_summary_compact()

        _calc_section_title(
            "Businessberechnung",
            "Aggregation der eindeutigen technischen Bausteine je Schutzziel.",
        )

        def render_goal(goal: str) -> None:
            """Zeigt Schutzziel in der Streamlit-Oberfläche an."""
            trace = business_trace(
                goal,
                st.session_state.components,
                st.session_state.direct_usages,
                st.session_state.blocks,
                st.session_state.block_members,
            )
            contributions = trace["contributions"].copy()
            result = trace["result"]
            goal_tex = _latex_goal(goal)

            formula = (
                r"\begin{aligned}"
                f"I_{{B,j,{goal_tex}}}&=\\sum_{{\\substack{{p\\\\j\\in D_p}}}}I_{{j,p,{goal_tex}}}"
                r"\\[5pt]"
                f"R_{{B,j,{goal_tex}}}&=I_{{B,j,{goal_tex}}}P_{{j,{goal_tex}}}"
                r"\\[5pt]"
                f"P_{{B,{goal_tex}}}&=1-\\prod_{{j\\in U_B}}(1-P_{{j,{goal_tex}}})"
                r"\\[5pt]"
                f"R_{{B,{goal_tex}}}&=\\sum_{{j\\in U_B}}R_{{B,j,{goal_tex}}}"
                r"\\[5pt]"
                f"I_{{B,{goal_tex}}}&=\\frac{{R_{{B,{goal_tex}}}}}{{P_{{B,{goal_tex}}}}},\\quad P_{{B,{goal_tex}}}>0"
                r"\end{aligned}"
            )

            values = pd.DataFrame(
                [
                    {
                        "Baustein": f"{row.element_id} · {row.element_name}",
                        "P": _format_probability(float(row.probability)),
                        "Impact": _format_currency(float(row.impact)),
                        "Risikowert": _format_currency(float(row.risk)),
                    }
                    for row in contributions.itertuples()
                ]
            )

            p_terms = r"\cdot".join(
                f"(1-{_latex_decimal(value)})"
                for value in contributions["probability"].astype(float).tolist()
            ) or "1"
            r_terms = " + ".join(
                _latex_currency(value)
                for value in contributions["risk"].astype(float).tolist()
            ) or "0"

            calculation = (
                r"\begin{aligned}"
                f"P_{{B,{goal_tex}}}&=1-{p_terms}"
                r"\\[3pt]"
                f"&={_latex_decimal(float(result['probability']))}"
                f"={_latex_percent(float(result['probability']))}"
                r"\\[6pt]"
                f"R_{{B,{goal_tex}}}&={r_terms}"
                r"\\[3pt]"
                f"&={_latex_currency(float(result['risk']))}"
                r"\\[6pt]"
                f"I_{{B,{goal_tex}}}"
                f"&=\\frac{{{_latex_currency(float(result['risk']))}}}"
                f"{{{_latex_decimal(float(result['probability']))}}}"
                r"\\[3pt]"
                f"&={_latex_currency(float(result['impact']))}"
                r"\end{aligned}"
            )

            _calc_goal_title(goal)
            _render_four_step_result(
                formula_latex=formula,
                values=values,
                calculation_latex=calculation,
                result_table=pd.DataFrame(
                    [
                        {
                            "Probability": _format_probability(
                                float(result["probability"])
                            ),
                            "Impact": _format_currency(float(result["impact"])),
                            "Risikowert": _format_currency(float(result["risk"])),
                        }
                    ]
                ),
            )

        _render_goal_grid(render_goal)

    _section_anchor("calc-result")
    st.divider()
    st.markdown("## 06 · Business-Ergebnis")
    st.caption("Endpunkt der Bottom-up-Berechnung.")

    with st.expander(
        "Business-Ergebnis anzeigen",
        expanded=_calculation_sections_expanded(),
    ):
        _render_business_result_panel(business)
        _calc_section_title(
            "Schutzzielübergreifende Aggregation",
            "Addition der vier jährlichen Risikowerte des Businessobjekts.",
        )
        _render_total_risk_calculation(business, "B")


def _render_direct_business_contexts_compact() -> None:
    """Zeigt die Prozesskontexte direkt verwendeter Komponenten kompakt an."""
    if st.session_state.direct_usages.empty:
        return

    st.markdown("### Direkte Komponenten")
    process_names = _process_name_map()

    rows = []
    for component_id, usages in st.session_state.direct_usages.groupby(
        "component_id",
        sort=False,
    ):
        component_id = str(component_id)
        component_rows = st.session_state.components.loc[
            st.session_state.components["component_id"].astype(str)
            == component_id
        ]
        if component_rows.empty:
            continue
        component = component_rows.iloc[0]

        usage_labels = " · ".join(
            (
                f"{row.process_id} "
                f"({process_names.get(str(row.process_id), '')})"
            )
            for row in usages.itertuples()
        )

        row = {
            "Komponente": f"{component_id} · {component['name']}",
            "Verwendungen": usage_labels,
        }

        for goal in GOAL_LABELS:
            probability_column, impact_column = TRACE_GOALS[goal]
            probability = float(component[probability_column])
            impacts = usages[impact_column].astype(float).tolist()
            total_impact = sum(impacts)
            risk = total_impact * probability

            row[f"{GOAL_LABELS[goal].split(' – ')[0]} Impact"] = _format_currency(total_impact)
            row[f"{GOAL_LABELS[goal].split(' – ')[0]} P"] = _format_probability(probability)
            row[f"{GOAL_LABELS[goal].split(' – ')[0]} Risikowert"] = _format_currency(risk)

        rows.append(row)

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
        column_config={
            "Komponente": st.column_config.TextColumn(width="medium"),
            "Verwendungen": st.column_config.TextColumn(width="large"),
        },
    )

    st.info(
        "Bei mehrfacher direkter Verwendung werden die Impacts addiert. "
        "Die Probability derselben technischen Komponente wird auf Business-Ebene "
        "nur einmal angesetzt."
    )


def _render_business_block_summary_compact() -> None:
    """Zeigt die Zusammenfassung der Zwischenblöcke auf Business-Ebene an."""
    if st.session_state.blocks.empty:
        return

    st.markdown("### Z-Blöcke")

    rows = []
    for block in st.session_state.blocks.itertuples():
        result = calculate_block(
            str(block.block_id),
            st.session_state.components,
            st.session_state.blocks,
            st.session_state.block_members,
        )

        row = {
            "Z-Block": f"{block.block_id} · {block.name}",
            "Prozess": str(block.process_id),
        }
        for goal in GOAL_LABELS:
            row[f"{GOAL_LABELS[goal].split(' – ')[0]} P"] = _format_probability(
                float(result[goal]["probability"])
            )
            row[f"{GOAL_LABELS[goal].split(' – ')[0]} Risikowert"] = _format_currency(
                float(result[goal]["risk"])
            )
        rows.append(row)

    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
    )


def _total_risk_calculation_latex(
    goal_results: pd.DataFrame,
    level: str,
) -> str:
    """Zeigt die vier Einzelbeträge und ihre ungerundete Summe als Rechenweg."""
    total = total_risk(goal_results)
    amounts = {
        goal: float(goal_results.loc[goal_results["goal"] == goal, "risk"].iloc[0])
        for goal in ("A", "C", "I", "Au")
    }
    a, c, i, au = (_latex_currency(amounts[goal]) for goal in ("A", "C", "I", "Au"))
    return (
        r"\begin{aligned}"
        rf"R_{{{level},\mathrm{{Ges}}}}"
        rf"&=R_{{{level},\mathrm{{Av}}}}+R_{{{level},\mathrm{{Conf}}}}"
        r"\\[2pt]"
        rf"&\quad+R_{{{level},\mathrm{{Int}}}}+R_{{{level},\mathrm{{Au}}}}"
        r"\\[5pt]"
        f"&=({a}+{c})"
        r"\\[2pt]"
        rf"&\quad+({i}+{au})"
        r"\\[5pt]"
        rf"&\approx\boxed{{{_latex_currency(total)}}}"
        r"\end{aligned}"
    )


def _render_total_risk_calculation(
    goal_results: pd.DataFrame,
    level: str,
) -> None:
    """Stellt die Gesamtrisikoberechnung als vier nachvollziehbare Schritte dar."""
    total = total_risk(goal_results)
    _calc_step("Formel", 1)
    st.latex(
        rf"R_{{{level},\mathrm{{Ges}}}}="
        rf"\sum_{{s\in\{{\mathrm{{Av}},\mathrm{{Conf}},\mathrm{{Int}},\mathrm{{Au}}\}}}}R_{{{level},s}}"
    )

    _calc_step("Werte", 2)
    st.dataframe(
        pd.DataFrame([
            {
                "Schutzziel": GOAL_LABELS[goal],
                "Risikowert": _format_currency(float(
                    goal_results.loc[goal_results["goal"] == goal, "risk"].iloc[0]
                )),
            }
            for goal in ("A", "C", "I", "Au")
        ]),
        hide_index=True,
        width="stretch",
    )

    _calc_step("Berechnung", 3)
    st.latex(_total_risk_calculation_latex(goal_results, level))
    st.caption(
        "Die Berechnung erfolgt mit ungerundeten Risikowerten. "
        "Die dargestellten Einzelbeträge sind auf Cent gerundet."
    )

    _calc_step("Ergebnis", 4)
    st.metric("Gesamtrisikowert pro Jahr", _format_currency(total))


def _render_business_result_panel(business: pd.DataFrame) -> None:
    """Zeigt das Ergebnis eines Schutzziels auf Business-Ebene an."""
    result_rows = []
    for goal in GOAL_LABELS:
        row = business.loc[business["goal"] == goal].iloc[0]
        result_rows.append(
            {
                "Schutzziel": GOAL_LABELS[goal],
                "Probability": _format_probability(float(row["probability"])),
                "Impact": _format_currency(float(row["impact"])),
                "Risikowert": _format_currency(float(row["risk"])),
            }
        )

    st.html(
        """
        <div class="calc-result-banner">
            <div>
                <span>Bottom-up abgeschlossen</span>
                <strong>Business-Ergebnis</strong>
            </div>
            <div>Technische Eingaben → technische Detailebene → Prozesse → Business</div>
        </div>
        """,
        width="stretch",
    )

    result_rows.append({
        "Schutzziel": "Gesamtrisikowert pro Jahr",
        "Probability": "–",
        "Impact": "–",
        "Risikowert": _format_currency(total_risk(business)),
    })
    st.dataframe(
        pd.DataFrame(result_rows),
        hide_index=True,
        width="stretch",
    )

    columns = st.columns(4)
    for column, goal in zip(columns, GOAL_LABELS):
        row = business.loc[business["goal"] == goal].iloc[0]
        column.metric(
            GOAL_LABELS[goal],
            _format_currency(float(row["risk"])),
            help=(
                f"Probability: {_format_probability(float(row['probability']))} · "
                f"Impact: {_format_currency(float(row['impact']))}"
            ),
        )


def _process_used_component_ids() -> list[str]:
    """Ermittelt die auf Prozessebene direkt oder in Z-Blöcken verwendeten Komponenten."""
    used: set[str] = set()

    if not st.session_state.direct_usages.empty:
        used.update(st.session_state.direct_usages["component_id"].astype(str).tolist())
    if not st.session_state.block_members.empty:
        used.update(st.session_state.block_members["component_id"].astype(str).tolist())

    return [
        str(component_id)
        for component_id in st.session_state.components["component_id"].tolist()
        if str(component_id) in used
    ]


def _used_component_ids() -> list[str]:
    """Ermittelt verwendete Prozesskomponenten einschließlich ihrer technischen Unterkomponenten."""
    roots = _process_used_component_ids()
    used_with_details = set(
        technical_descendant_ids(
            roots,
            st.session_state.technical_members,
            include_roots=True,
        )
    )
    return [
        str(component_id)
        for component_id in st.session_state.components["component_id"].tolist()
        if str(component_id) in used_with_details
    ]


def _ordered_process_entries(process_id: str) -> list[dict[str, object]]:
    """Liefert die Prozessschritte in ihrer fachlichen Reihenfolge."""
    entries: list[dict[str, object]] = []

    usages = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["process_id"].astype(str)
        == str(process_id)
    ]
    for _, usage in usages.iterrows():
        entries.append(
            {
                "kind": "direct",
                "order": float(usage["sequence_order"]),
                "row": usage,
            }
        )

    blocks = st.session_state.blocks.loc[
        st.session_state.blocks["process_id"].astype(str)
        == str(process_id)
    ]
    for _, block in blocks.iterrows():
        entries.append(
            {
                "kind": "block",
                "order": float(block["sequence_order"]),
                "row": block,
            }
        )

    return sorted(entries, key=lambda entry: (entry["order"], entry["kind"]))


def _ordered_process_contributions(
    process_id: str,
    contributions: pd.DataFrame,
) -> pd.DataFrame:
    """Liefert die Risikobeiträge eines Prozesses in definierter Reihenfolge."""
    if contributions.empty:
        return contributions

    order_map: dict[str, float] = {}

    usages = st.session_state.direct_usages.loc[
        st.session_state.direct_usages["process_id"].astype(str)
        == str(process_id)
    ]
    for usage in usages.itertuples():
        order_map[str(usage.component_id)] = float(usage.sequence_order)

    blocks = st.session_state.blocks.loc[
        st.session_state.blocks["process_id"].astype(str)
        == str(process_id)
    ]
    for block in blocks.itertuples():
        order_map[str(block.block_id)] = float(block.sequence_order)

    ordered = contributions.copy()
    ordered["_sequence_order"] = ordered["element_id"].astype(str).map(
        order_map
    )
    ordered["_sequence_order"] = ordered["_sequence_order"].fillna(999999.0)
    return (
        ordered
        .sort_values(["_sequence_order", "element_id"])
        .drop(columns="_sequence_order")
        .reset_index(drop=True)
    )


def _process_name_map() -> dict[str, str]:
    """Erstellt eine Zuordnung von Prozess-IDs zu Prozessnamen."""
    if st.session_state.processes.empty:
        return {}

    return {
        str(row.process_id): str(row.name)
        for row in st.session_state.processes.itertuples()
    }



def _latex_goal(goal: str) -> str:
    """Bereitet Schutzziel für die mathematische Darstellung auf."""
    return {
        "A": r"\mathrm{Av}",
        "C": r"\mathrm{Conf}",
        "I": r"\mathrm{Int}",
        "Au": r"\mathrm{Au}",
    }[goal]


def _availability_example_latex(
    failure_rate: float,
    repair_rate: float,
    probability: float,
) -> str:
    """Erzeugt die konkrete Availability-Beispielrechnung als LaTeX."""
    return (
        r"P_{k,\mathrm{Av}}="
        + rf"\frac{{{_latex_decimal(failure_rate)}}}"
        + rf"{{{_latex_decimal(failure_rate)}+{_latex_decimal(repair_rate)}}}"
        + rf"={_latex_decimal(probability)}"
    )


def _latex_decimal(value: float, digits: int = 6) -> str:
    """Bereitet einen Dezimalwert für die mathematische Darstellung auf."""
    number = f"{float(value):.{digits}f}".rstrip("0").rstrip(".")
    if not number:
        number = "0"

    if "." in number:
        integer, fraction = number.split(".", 1)
        return f"{integer}{{,}}{fraction}"
    return number


def _latex_percent(value: float) -> str:
    """Bereitet einen Prozentwert für die mathematische Darstellung auf."""
    number = f"{float(value) * 100:.4f}".rstrip("0").rstrip(".")
    if "." in number:
        integer, fraction = number.split(".", 1)
        number = f"{integer}{{,}}{fraction}"
    return number + r"\%"


def _latex_currency(value: float) -> str:
    """Bereitet einen Geldbetrag für die mathematische Darstellung auf."""
    if pd.isna(value):
        return r"\text{nicht ableitbar}"
    formatted = _format_currency_plain(float(value))
    formatted = formatted.replace(",", "{,}")
    return formatted + r"\,\text{€}"


def _format_decimal(value: float) -> str:
    """Formatiert einen Dezimalwert für die Ausgabe."""
    return (f"{float(value):.6f}".rstrip("0").rstrip(".") or "0").replace(".", ",")


def _format_currency_plain(value: float) -> str:
    """Formatiert einen Geldbetrag ohne zusätzliche HTML-Formatierung."""
    if pd.isna(value):
        return "nicht ableitbar"
    return (
        f"{float(value):,.2f}"
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


def _has_modeling() -> bool:
    """Prüft, ob die Modellierung vorhanden ist."""
    return not st.session_state.direct_usages.empty or not st.session_state.blocks.empty


def _format_probability(value: float) -> str:
    """Formatiert eine Wahrscheinlichkeit für die Ausgabe."""
    return f"{value * 100:.4f} %".replace(".", ",")


def _format_currency(value: float) -> str:
    """Formatiert einen Geldbetrag für die Ausgabe."""
    if pd.isna(value):
        return "nicht ableitbar"
    return f"{value:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
