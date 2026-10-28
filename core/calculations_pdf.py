"""Erzeugt den PDF-Bericht mit Eingabedaten, Rechenwegen und Ergebnissen des Bewertungsmodells.

Autor: Udo Schmidt
"""

from __future__ import annotations

from datetime import datetime
from html import escape
from io import BytesIO

import pandas as pd
import matplotlib as mpl
from matplotlib.font_manager import FontProperties
from matplotlib.mathtext import math_to_image
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Drawing
from reportlab.platypus import (
    CondPageBreak,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from svglib.svglib import svg2rlg

from core.calculation_trace import block_trace, business_trace, process_trace, technical_decomposition_trace
from core.dashboard import total_risk
from core.document_metadata import DOCUMENT_AUTHOR
from core.engine import (
    calculate_business_results,
    calculate_direct_usage,
    calculate_process_results,
    component_probability,
)
from core.technical import (
    technical_decomposition_postorder,
    technical_descendant_ids,
    technical_relation_label,
)


PAGE_SIZE = landscape(A4)
PAGE_WIDTH, PAGE_HEIGHT = PAGE_SIZE
MARGIN_X = 12 * mm
MARGIN_TOP = 13 * mm
MARGIN_BOTTOM = 13 * mm
GOAL_ORDER = ["A", "C", "I", "Au"]
GOAL_LABELS = {
    "A": "Av – Availability",
    "C": "Conf – Confidentiality",
    "I": "Int – Integrity",
    "Au": "Au – Authenticity",
}


# Der Bericht wird in Eingaben, technische Berechnung, Prozesse, Business und Ergebnis gegliedert.
def export_calculation_report_pdf(
    *,
    business_name: str,
    components: pd.DataFrame,
    processes: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_decompositions: pd.DataFrame | None = None,
    technical_members: pd.DataFrame | None = None,
) -> bytes:
    """Erzeugt einen ausführlichen PDF-Bericht mit den Rechenschritten des aktuellen Modells."""
    if processes.empty:
        raise ValueError("Für den PDF-Export muss mindestens ein Prozess vorhanden sein.")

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

    process_results = calculate_process_results(
        processes,
        components,
        direct_usages,
        blocks,
        block_members,
    )
    business_results = calculate_business_results(
        components,
        direct_usages,
        blocks,
        block_members,
    )

    buffer = BytesIO()
    title = business_name.strip() or "Businessobjekt"
    doc = SimpleDocTemplate(
        buffer,
        pagesize=PAGE_SIZE,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP + 8 * mm,
        bottomMargin=MARGIN_BOTTOM,
        title="Berechnungen",
        author=DOCUMENT_AUTHOR,
        creator=DOCUMENT_AUTHOR,
        producer=DOCUMENT_AUTHOR,
    )
    styles = _styles()
    story: list[object] = []

    story.extend(
        [
            Paragraph("Berechnungen", styles["title"]),
            Paragraph(escape(title), styles["business"]),
            Paragraph(
                f"Stand: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
                styles["meta"],
            ),
            Spacer(1, 9),
            Paragraph(
                "Bottom-up-Rechenweg: technische Eingangswerte -> technische Detailebene -> "
                "technische Bausteine -> Prozesswerte -> Businessaggregation -> Business-Ergebnis.",
                styles["body"],
            ),
            Spacer(1, 12),
        ]
    )

    # Deckblatt bleibt separat. Jeder Hauptpunkt 01-06 beginnt auf
    # einer neuen Seite, unabhängig davon, wie viel Platz vorher noch frei ist.
    story.append(PageBreak())
    _section_01_inputs(
        story,
        styles,
        components=components,
        direct_usages=direct_usages,
        block_members=block_members,
        technical_members=technical_members,
    )

    story.append(PageBreak())
    _section_02_technical_detail(
        story,
        styles,
        components=components,
        direct_usages=direct_usages,
        block_members=block_members,
        technical_decompositions=technical_decompositions,
        technical_members=technical_members,
    )

    story.append(PageBreak())
    _section_03_technical(
        story,
        styles,
        components=components,
        processes=processes,
        direct_usages=direct_usages,
        blocks=blocks,
        block_members=block_members,
    )

    story.append(PageBreak())
    _section_03_processes(
        story,
        styles,
        components=components,
        processes=processes,
        process_results=process_results,
        direct_usages=direct_usages,
        blocks=blocks,
        block_members=block_members,
    )

    story.append(PageBreak())
    _section_04_business(
        story,
        styles,
        components=components,
        direct_usages=direct_usages,
        blocks=blocks,
        block_members=block_members,
    )

    story.append(PageBreak())
    _section_05_result(story, styles, business_results)

    doc.build(
        story,
        onFirstPage=lambda c, d: _header_footer(c, d, title),
        onLaterPages=lambda c, d: _header_footer(c, d, title),
    )
    return buffer.getvalue()


def _section_01_inputs(
    story: list[object],
    styles: dict[str, ParagraphStyle],
    *,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_members: pd.DataFrame,
) -> None:
    """Erzeugt den Abschnitt mit den Eingabedaten des Berechnungsberichts."""
    story.extend(
        [
            _section_heading("01 - Technische Eingangswerte", styles),
            Paragraph(
                "Verwendete Komponenten und ihre technischen Probability-Eingaben.",
                styles["body"],
            ),
            Spacer(1, 6),
            KeepTogether(
                [
                    _step_label("Formel", styles),
                    _math_formula_box(
                        [
                            r"P_{k,\mathrm{Av}}=\frac{\lambda_k}{\lambda_k+\mu_k}",
                            r"R_{k,p,s}=I_{k,p,s}\cdot P_{k,s}",
                            r"I=\frac{R}{P},\quad P>0",
                        ],
                        styles,
                    ),
                ]
            ),
            Spacer(1, 7),
        ]
    )

    root_ids = _used_component_ids(direct_usages, block_members)
    used_ids = technical_descendant_ids(root_ids, technical_members, include_roots=True)
    rows: list[list[object]] = [
        ["Komponente", "lambda [1/h]", "mu [1/h]", "Av", "Conf", "Int", "Au"]
    ]
    for component_id in used_ids:
        selected = components.loc[
            components["component_id"].astype(str) == component_id
        ]
        if selected.empty:
            continue
        row = selected.iloc[0]
        is_derived = str(row.get("probability_mode", "direct")) == "derived"
        rows.append(
            [
                f"{component_id} - {row['name']}" + (" (techn. Zerlegung)" if is_derived else ""),
                "-" if is_derived else _decimal(float(row["failure_rate"]), 8),
                "-" if is_derived else _decimal(float(row["repair_rate"]), 8),
                _percent(component_probability(row, "A")),
                _percent(component_probability(row, "C")),
                _percent(component_probability(row, "I")),
                _percent(component_probability(row, "Au")),
            ]
        )

    story.append(
        _table(
            rows,
            styles,
            col_widths=[70 * mm, 30 * mm, 30 * mm, 24 * mm, 24 * mm, 24 * mm, 24 * mm],
        )
    )



def _section_02_technical_detail(
    story: list[object],
    styles: dict[str, ParagraphStyle],
    *,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_decompositions: pd.DataFrame,
    technical_members: pd.DataFrame,
) -> None:
    """Erzeugt den Abschnitt zur rekursiven technischen Detailebene."""
    story.extend(
        [
            _section_heading("02 - Technische Detailebene", styles),
            Paragraph(
                "Technische Zerlegungen bestimmen die Probabilities der übergeordneten Komponenten.",
                styles["body"],
            ),
            Spacer(1, 8),
        ]
    )

    root_ids = _used_component_ids(direct_usages, block_members)
    ordered_parents = technical_decomposition_postorder(
        root_ids,
        technical_decompositions,
        technical_members,
    )
    if not ordered_parents:
        story.append(
            Paragraph(
                "Für die verwendeten technischen Bausteine ist keine technische Zerlegung hinterlegt.",
                styles["note"],
            )
        )
        return

    for component_id in ordered_parents:
        trace = technical_decomposition_trace(
            component_id,
            components,
            technical_decompositions,
            technical_members,
        )
        relation_type = str(trace["relation_type"])
        story.append(CondPageBreak(58 * mm))
        story.append(
            _entity_heading(
                f"{trace['component_id']} - {trace['component_name']}",
                f"Technische Zerlegung / {technical_relation_label(relation_type)}",
                styles,
            )
        )
        story.append(Spacer(1, 4))

        rows: list[list[object]] = [
            ["Unterkomponente", "Quelle", "Gewicht", "Av", "Conf", "Int", "Au"]
        ]
        for member in trace["members"]:
            child = member["trace"]
            rows.append(
                [
                    f"{child['component_id']} - {child['component_name']}",
                    "Technische Zerlegung" if child["relation_type"] is not None else "Direkte Eingabe",
                    _percent(float(member["weight"])) if relation_type == "weighted" else "-",
                    _percent(float(child["probabilities"]["A"])),
                    _percent(float(child["probabilities"]["C"])),
                    _percent(float(child["probabilities"]["I"])),
                    _percent(float(child["probabilities"]["Au"])),
                ]
            )

        story.append(
            _table(
                rows,
                styles,
                col_widths=[60 * mm, 42 * mm, 24 * mm, 27 * mm, 27 * mm, 27 * mm, 27 * mm],
                body_font_size=7.7,
            )
        )
        story.append(Spacer(1, 4))
        story.append(
            KeepTogether(
                [
                    _step_label("Berechnung", styles),
                    _math_formula_box(
                        _technical_decomposition_math_lines(trace),
                        styles,
                        font_size=9.0,
                    ),
                ]
            )
        )
        result_rows: list[list[object]] = [["Schutzziel", "Probability"]]
        for goal in GOAL_ORDER:
            result_rows.append(
                [GOAL_LABELS[goal], _percent(float(trace["probabilities"][goal]))]
            )
        story.append(Spacer(1, 4))
        story.append(
            _table(
                result_rows,
                styles,
                col_widths=[68 * mm, 42 * mm],
            )
        )
        story.append(Spacer(1, 9))


def _section_03_technical(
    story: list[object],
    styles: dict[str, ParagraphStyle],
    *,
    components: pd.DataFrame,
    processes: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Erzeugt den Abschnitt mit den technischen Berechnungen."""
    story.extend(
        [
            _section_heading("03 - Technische Bausteine", styles),
            Paragraph(
                "Direkte Komponenten und Z-Blöcke werden zunächst einzeln berechnet.",
                styles["body"],
            ),
            Spacer(1, 8),
        ]
    )

    ordered = processes.sort_values("sort_order")
    for process in ordered.itertuples():
        process_id = str(process.process_id)
        entries = _ordered_process_entries(process_id, direct_usages, blocks)
        if not entries:
            continue

        story.append(CondPageBreak(48 * mm))
        story.append(_process_heading(process_id, str(process.name), styles))
        story.append(Spacer(1, 4))

        for kind, identifier in entries:
            if kind == "direct":
                usage_rows = direct_usages.loc[
                    direct_usages["usage_id"].astype(str) == identifier
                ]
                if usage_rows.empty:
                    continue
                _direct_usage_story(
                    story,
                    styles,
                    usage_rows.iloc[0],
                    components,
                )
            else:
                _block_story(
                    story,
                    styles,
                    identifier,
                    components,
                    blocks,
                    block_members,
                )
            story.append(Spacer(1, 8))


def _direct_usage_story(
    story: list[object],
    styles: dict[str, ParagraphStyle],
    usage: pd.Series,
    components: pd.DataFrame,
) -> None:
    """Erzeugt die textliche Herleitung für eine direkte Nutzung im Berechnungsbericht."""
    component_id = str(usage["component_id"])
    component_rows = components.loc[
        components["component_id"].astype(str) == component_id
    ]
    if component_rows.empty:
        return
    component = component_rows.iloc[0]
    result = calculate_direct_usage(usage, components)

    story.append(CondPageBreak(42 * mm))
    story.extend(
        [
            _entity_heading(
                f"{component_id} - {component['name']}",
                f"Direkte Komponente / {usage['usage_id']}",
                styles,
            ),
            KeepTogether(
                [
                    _step_label("Formel", styles),
                    _math_formula_box([r"R_{k,p,s}=I_{k,p,s}\cdot P_{k,s}"], styles),
                ]
            ),
            Spacer(1, 4),
        ]
    )

    rows: list[list[object]] = [["Ziel", "Probability", "Impact", "Risikowert"]]
    calc_lines: list[str] = []
    for goal in GOAL_ORDER:
        value = result[goal]
        p = float(value["probability"])
        impact = float(value["impact"])
        risk = float(value["risk"])
        rows.append(
            [
                GOAL_LABELS[goal],
                _percent(p),
                _currency(impact),
                _currency(risk),
            ]
        )
        goal_tex = _math_goal(goal)
        calc_lines.append(
            f"R_{{{goal_tex}}}={_math_currency(impact)}\\cdot"
            f"{_math_decimal(p)}={_math_currency(risk)}"
        )

    story.append(
        _table(
            rows,
            styles,
            col_widths=[48 * mm, 42 * mm, 54 * mm, 54 * mm],
        )
    )
    story.extend(
        [
            Spacer(1, 4),
            KeepTogether(
                [
                    _step_label("Berechnung", styles),
                    _math_formula_box(calc_lines, styles, font_size=9.7),
                ]
            ),
        ]
    )

def _block_story(
    story: list[object],
    styles: dict[str, ParagraphStyle],
    block_id: str,
    components: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Erzeugt die textliche Erläuterung einer Blockberechnung."""
    block_rows = blocks.loc[blocks["block_id"].astype(str) == block_id]
    if block_rows.empty:
        return
    block = block_rows.iloc[0]
    block_type = str(block["block_type"])

    story.append(CondPageBreak(58 * mm))
    story.extend(
        [
            KeepTogether(
                [
                    _entity_heading(
                        f"{block_id} - {block['name']}",
                        "Gewichteter Z-Block" if block_type == "weighted" else "Redundanz-Z-Block",
                        styles,
                    ),
                    _step_label("Formel", styles),
                    _math_formula_box(
                        _block_formula_math_lines(block_type),
                        styles,
                        font_size=9.8,
                    ),
                ]
            ),
            Spacer(1, 4),
        ]
    )

    members = block_members.loc[
        block_members["block_id"].astype(str) == block_id
    ]
    member_rows: list[list[object]] = [["Komponente", "Gewicht"]]
    for member in members.itertuples():
        component_rows = components.loc[
            components["component_id"].astype(str) == str(member.component_id)
        ]
        name = (
            str(component_rows.iloc[0]["name"])
            if not component_rows.empty
            else str(member.component_id)
        )
        weight = "-" if pd.isna(member.weight) else _weight_percent(float(member.weight))
        member_rows.append([f"{member.component_id} - {name}", weight])
    story.append(_table(member_rows, styles, col_widths=[120 * mm, 35 * mm]))
    story.append(Spacer(1, 5))

    for goal in GOAL_ORDER:
        trace = block_trace(block_id, goal, components, blocks, block_members)
        result = trace["result"]
        goal_members = pd.DataFrame(trace["members"])

        value_rows: list[list[object]] = [["Komponente", "P", "Impact", "Gewicht"]]
        for row in goal_members.itertuples():
            weight = "-" if block_type != "weighted" else _weight_percent(float(row.weight))
            value_rows.append(
                [
                    f"{row.component_id} - {row.component_name}",
                    _percent(float(row.probability)),
                    _currency(float(row.impact)),
                    weight,
                ]
            )

        # Ein Schutzziel innerhalb eines Z-Blocks bleibt als vollständiger
        # Rechenblock zusammen. So landet nicht nur die Ergebnistabelle auf
        # der Folgeseite.
        goal_story = [
            _goal_heading(GOAL_LABELS[goal], styles),
            _table(
                value_rows,
                styles,
                col_widths=[90 * mm, 32 * mm, 45 * mm, 32 * mm],
                body_font_size=6.9,
            ),
            Spacer(1, 3),
            _step_label("Berechnung", styles),
            _math_formula_box(
                _block_calculation_math_lines(trace),
                styles,
                font_size=9.2,
            ),
            Spacer(1, 3),
            _step_label("Ergebnis", styles),
            _table(
                [["Probability", "Impact", "Risikowert"], [
                    _percent(float(result["probability"])),
                    _currency(float(result["impact"])),
                    _currency(float(result["risk"])),
                ]],
                styles,
                col_widths=[48 * mm, 52 * mm, 52 * mm],
            ),
            Spacer(1, 5),
        ]
        story.append(KeepTogether(goal_story))

def _section_03_processes(
    story: list[object],
    styles: dict[str, ParagraphStyle],
    *,
    components: pd.DataFrame,
    processes: pd.DataFrame,
    process_results: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Erzeugt den Abschnitt mit den Berechnungen auf Prozessebene."""
    story.extend(
        [
            _section_heading("04 - Prozesswerte", styles),
            Paragraph(
                "Die Ergebnisse aus Schritt 02 werden je Prozess aggregiert.",
                styles["body"],
            ),
            Spacer(1, 5),
            KeepTogether(
                [
                    _step_label("Formel", styles),
                    _math_formula_box(
                        [
                            r"P_{p,s}=1-\prod_{d\in D_p}(1-P_{d,s})",
                            r"R_{p,s}=\sum_{d\in D_p}R_{d,p,s}",
                            r"I_{p,s}=\frac{R_{p,s}}{P_{p,s}}",
                            r"R_{p,\mathrm{Ges}}=\sum_s R_{p,s}",
                        ],
                        styles,
                    ),
                ]
            ),
            Spacer(1, 8),
        ]
    )

    for process in processes.sort_values("sort_order").itertuples():
        process_id = str(process.process_id)
        process_rows = process_results.loc[
            process_results["process_id"].astype(str) == process_id
        ]
        if process_rows.empty:
            continue

        story.append(CondPageBreak(55 * mm))
        story.append(_process_heading(process_id, str(process.name), styles))
        story.append(Spacer(1, 4))

        result_table = [["Kennzahl", *[GOAL_LABELS[g] for g in GOAL_ORDER]]]
        for metric, column, formatter in (
            ("Probability", "probability", _percent),
            ("Impact", "impact", _currency),
            ("Risikowert", "risk", _currency),
        ):
            result_table.append(
                [
                    metric,
                    *[
                        formatter(
                            float(
                                process_rows.loc[
                                    process_rows["goal"] == goal,
                                    column,
                                ].iloc[0]
                            )
                        )
                        for goal in GOAL_ORDER
                    ],
                ]
            )
        story.append(
            _table(
                result_table,
                styles,
                col_widths=[38 * mm, 45 * mm, 45 * mm, 45 * mm, 45 * mm],
            )
        )
        story.append(Spacer(1, 3))
        story.append(Paragraph(
            f"Gesamtrisikowert pro Jahr: <b>{escape(_currency(total_risk(process_rows)))}</b> "
            "(Summe der vier Risikowerte)",
            styles["body"],
        ))
        story.append(Spacer(1, 5))

        for goal in GOAL_ORDER:
            trace = process_trace(
                process_id,
                goal,
                components,
                direct_usages,
                blocks,
                block_members,
            )
            contributions = trace["contributions"]
            result = trace["result"]
            story.append(CondPageBreak(30 * mm))
            story.append(_goal_heading(GOAL_LABELS[goal], styles))
            rows: list[list[object]] = [["Baustein", "Typ", "P", "Risikowert"]]
            for row in contributions.itertuples():
                rows.append(
                    [
                        f"{row.element_id} - {row.element_name}",
                        row.element_type,
                        _percent(float(row.probability)),
                        _currency(float(row.risk)),
                    ]
                )
            story.append(
                _table(
                    rows,
                    styles,
                    col_widths=[90 * mm, 46 * mm, 30 * mm, 40 * mm],
                )
            )
            story.append(Spacer(1, 3))
            story.append(
                KeepTogether(
                    [
                        _step_label("Berechnung", styles),
                        _math_formula_box(
                            _process_calculation_math_lines(
                                process_id,
                                goal,
                                contributions,
                                result,
                            ),
                            styles,
                            font_size=9.2,
                        ),
                    ]
                )
            )
            story.append(Spacer(1, 6))

        story.append(CondPageBreak(42 * mm))
        story.append(KeepTogether([
            _step_label("Schutzzielübergreifende Aggregation - Rechenweg", styles),
            _math_formula_box(
                _total_risk_calculation_math_lines(process_rows, process_id),
                styles,
                font_size=9.2,
            ),
            Spacer(1, 3),
            Paragraph(
                "Berechnung aus den ungerundeten Risikowerten."
                "Die eingesetzten Beträge sind auf Cent gerundet dargestellt.",
                styles["small"],
            ),
            Spacer(1, 6),
        ]))


def _section_04_business(
    story: list[object],
    styles: dict[str, ParagraphStyle],
    *,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Erzeugt den Abschnitt zur Business-Aggregation im Berechnungsbericht."""
    story.extend(
        [
            _section_heading("05 - Businessaggregation", styles),
            Paragraph(
                "Direkte Komponenten werden über ihre prozessbezogenen Impacts zusammengeführt. "
                "Die Probability derselben technischen Komponente wird nur einmal verwendet.",
                styles["body"],
            ),
            Spacer(1, 5),
            KeepTogether(
                [
                    _step_label("Formel", styles),
                    _math_formula_box(
                        [
                            r"I_{B,j,s}=\sum_{\substack{p\\j\in D_p}}I_{j,p,s}",
                            r"R_{B,j,s}=I_{B,j,s}\cdot P_{j,s}",
                            r"P_{B,s}=1-\prod_{j\in U_B}(1-P_{j,s})",
                            r"R_{B,s}=\sum_{j\in U_B}R_{B,j,s}",
                            r"I_{B,s}=\frac{R_{B,s}}{P_{B,s}}",
                        ],
                        styles,
                        font_size=9.8,
                    ),
                ]
            ),
            Spacer(1, 8),
        ]
    )

    for goal in GOAL_ORDER:
        trace = business_trace(
            goal,
            components,
            direct_usages,
            blocks,
            block_members,
        )
        contributions = trace["contributions"]
        result = trace["result"]
        story.append(CondPageBreak(34 * mm))
        story.append(_goal_heading(GOAL_LABELS[goal], styles))
        rows: list[list[object]] = [["Baustein", "Typ", "Nutzung", "P", "Impact", "Risikowert"]]
        for row in contributions.itertuples():
            rows.append(
                [
                    f"{row.element_id} - {row.element_name}",
                    row.element_type,
                    str(int(row.uses)),
                    _percent(float(row.probability)),
                    _currency(float(row.impact)),
                    _currency(float(row.risk)),
                ]
            )
        story.append(
            _table(
                rows,
                styles,
                col_widths=[82 * mm, 42 * mm, 20 * mm, 28 * mm, 36 * mm, 36 * mm],
            )
        )
        story.append(Spacer(1, 3))
        story.append(
            KeepTogether(
                [
                    _step_label("Berechnung", styles),
                    _math_formula_box(
                        _business_calculation_math_lines(goal, contributions, result),
                        styles,
                        font_size=9.2,
                    ),
                ]
            )
        )
        story.append(Spacer(1, 8))


def _section_05_result(
    story: list[object],
    styles: dict[str, ParagraphStyle],
    business_results: pd.DataFrame,
) -> None:
    """Erzeugt den abschließenden Ergebnisabschnitt des Berechnungsberichts."""
    story.extend(
        [
            _section_heading("06 - Business-Ergebnis", styles),
            Paragraph(
                "Endpunkt der Bottom-up-Berechnung.",
                styles["body"],
            ),
            Spacer(1, 8),
        ]
    )

    rows: list[list[object]] = [["Kennzahl", *[GOAL_LABELS[g] for g in GOAL_ORDER]]]
    for metric, formatter in (
        ("Probability", _percent),
        ("Impact", _currency),
        ("Risikowert", _currency),
    ):
        rows.append(
            [
                metric,
                *[
                    formatter(
                        float(
                            business_results.loc[
                                business_results["goal"] == goal,
                                {"Probability": "probability", "Impact": "impact", "Risikowert": "risk"}[metric],
                            ].iloc[0]
                        )
                    )
                    for goal in GOAL_ORDER
                ],
            ]
        )
    story.append(
        _table(
            rows,
            styles,
            col_widths=[38 * mm, 45 * mm, 45 * mm, 45 * mm, 45 * mm],
            body_font_size=8.2,
        )
    )
    story.append(Spacer(1, 6))
    story.append(_step_label("Schutzzielübergreifende Aggregation", styles))
    story.append(_math_formula_box(
        [r"R_{B,\mathrm{Ges}}=R_{B,\mathrm{Av}}+R_{B,\mathrm{Conf}}+R_{B,\mathrm{Int}}+R_{B,\mathrm{Au}}"],
        styles,
        font_size=9.5,
    ))
    story.append(Spacer(1, 4))
    story.append(_step_label("Numerischer Rechenweg", styles))
    story.append(_math_formula_box(
        _total_risk_calculation_math_lines(business_results, "B"),
        styles,
        font_size=9.5,
    ))
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "Berechnung aus den ungerundeten Risikowerten. "
        "Die eingesetzten Beträge sind auf Cent gerundet dargestellt.",
        styles["small"],
    ))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        f"Gesamtrisikowert pro Jahr: <b>{escape(_currency(total_risk(business_results)))}</b>.",
        styles["body"],
    ))


def _styles() -> dict[str, ParagraphStyle]:
    """Definiert die Formatvorlagen für den jeweiligen PDF-Bericht."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CalcTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=24,
            textColor=colors.HexColor("#171717"),
            alignment=TA_LEFT,
            spaceAfter=2,
        ),
        "business": ParagraphStyle(
            "CalcBusiness",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=11.5,
            leading=14,
            textColor=colors.HexColor("#333333"),
        ),
        "meta": ParagraphStyle(
            "CalcMeta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.3,
            leading=9,
            textColor=colors.HexColor("#666666"),
        ),
        "section": ParagraphStyle(
            "CalcSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=18,
            textColor=colors.HexColor("#171717"),
            spaceAfter=5,
        ),
        "process": ParagraphStyle(
            "CalcProcess",
            parent=base["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=13,
            textColor=colors.HexColor("#202020"),
            spaceAfter=2,
        ),
        "entity": ParagraphStyle(
            "CalcEntity",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.6,
            leading=10.5,
            textColor=colors.HexColor("#202020"),
        ),
        "entity_meta": ParagraphStyle(
            "CalcEntityMeta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=6.9,
            leading=8.5,
            textColor=colors.HexColor("#666666"),
        ),
        "goal": ParagraphStyle(
            "CalcGoal",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.1,
            leading=10,
            textColor=colors.HexColor("#333333"),
            spaceBefore=2,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "CalcBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=10.3,
            textColor=colors.HexColor("#333333"),
        ),
        "small": ParagraphStyle(
            "CalcSmall",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=6.9,
            leading=8.5,
            textColor=colors.HexColor("#333333"),
        ),
        "formula": ParagraphStyle(
            "CalcFormula",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=7.2,
            leading=9.2,
            textColor=colors.HexColor("#303030"),
        ),
        "step": ParagraphStyle(
            "CalcStep",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=6.6,
            leading=8,
            textColor=colors.HexColor("#666666"),
            spaceBefore=2,
            spaceAfter=2,
        ),
        "note": ParagraphStyle(
            "CalcNote",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.1,
            leading=9.2,
            leftIndent=6,
            rightIndent=6,
            borderPadding=6,
            backColor=colors.HexColor("#F4F4F5"),
            textColor=colors.HexColor("#4B4B4B"),
        ),
    }


def _section_heading(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    """Erzeugt eine Überschrift für einen Hauptabschnitt des Berichts."""
    return Paragraph(escape(text), styles["section"])


def _process_heading(
    process_id: str,
    process_name: str,
    styles: dict[str, ParagraphStyle],
) -> Table:
    """Erzeugt eine Überschrift für einen Prozessschritt im Bericht."""
    table = Table(
        [[Paragraph(escape(f"{process_id} - {process_name}"), styles["process"])]] ,
        colWidths=[PAGE_WIDTH - 2 * MARGIN_X],
    )
    table.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -1), 0.8, colors.HexColor("#777777")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _entity_heading(
    title: str,
    meta: str,
    styles: dict[str, ParagraphStyle],
) -> Table:
    """Erzeugt eine Überschrift für einen berechneten Baustein."""
    table = Table(
        [[Paragraph(escape(title), styles["entity"]), Paragraph(escape(meta), styles["entity_meta"])]] ,
        colWidths=[150 * mm, 85 * mm],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.35, colors.HexColor("#BBBBBB")),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _goal_heading(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    """Erzeugt eine Überschrift für ein Schutzziel im Bericht."""
    return Paragraph(escape(text.upper()), styles["goal"])


def _step_label(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    """Erzeugt die Beschriftung eines Berechnungsschritts."""
    return Paragraph(escape(text.upper()), styles["step"])


def _math_formula_box(
    expressions: list[str],
    styles: dict[str, ParagraphStyle],
    *,
    font_size: float = 10.5,
) -> Table:
    """Erzeugt einen hervorgehobenen Bereich für eine mathematische Formel."""
    max_width = PAGE_WIDTH - 2 * MARGIN_X - 24
    content: list[list[object]] = []
    for expression in expressions:
        try:
            drawing = _math_formula_drawing(
                expression,
                max_width=max_width,
                font_size=font_size,
            )
            content.append([drawing])
        except Exception:
            # Der PDF-Export soll auch dann funktionieren, wenn eine spätere Formel
            # von Matplotlib-Mathtext nicht unterstützt wird.
            content.append([Paragraph(escape(expression), styles["formula"])])

    table = Table(content, colWidths=[PAGE_WIDTH - 2 * MARGIN_X - 12])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7F7F7")),
                ("BOX", (0, 0), (-1, -1), 0.35, colors.HexColor("#D4D4D4")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return table


def _math_formula_drawing(
    expression: str,
    *,
    max_width: float,
    font_size: float = 10.5,
) -> Drawing:
    """Rendert eine mathematische Formel als Vektorgrafik für das PDF."""
    buffer = BytesIO()
    math_expression = expression.strip()
    if not (math_expression.startswith("$") and math_expression.endswith("$")):
        math_expression = f"${math_expression}$"

    with mpl.rc_context(
        {
            "savefig.transparent": True,
            "savefig.facecolor": "none",
        }
    ):
        math_to_image(
            math_expression,
            buffer,
            format="svg",
            prop=FontProperties(family="DejaVu Sans", size=font_size),
            dpi=160,
            color="#303030",
        )
    buffer.seek(0)
    drawing = svg2rlg(buffer)
    if drawing is None:
        raise ValueError("Formel konnte nicht als SVG gerendert werden.")

    if drawing.width > max_width and drawing.width > 0:
        scale = max_width / drawing.width
        drawing.scale(scale, scale)
        drawing.width *= scale
        drawing.height *= scale
    return drawing

def _table(
    rows: list[list[object]],
    styles: dict[str, ParagraphStyle],
    *,
    col_widths: list[float] | None = None,
    body_font_size: float = 7.3,
) -> Table:
    """Erzeugt eine formatierte Tabelle für den Berechnungsbericht."""
    rendered: list[list[object]] = []
    for r_index, row in enumerate(rows):
        rendered_row = []
        for cell in row:
            text = "" if cell is None else str(cell)
            if r_index == 0:
                rendered_row.append(
                    Paragraph(f"<b>{escape(text)}</b>", styles["small"])
                )
            else:
                rendered_row.append(Paragraph(escape(text), styles["small"]))
        rendered.append(rendered_row)

    table = Table(rendered, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECECEC")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#303030")),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D3D3D3")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("FONTSIZE", (0, 1), (-1, -1), body_font_size),
            ]
        )
    )
    return table


def _block_formula_math_lines(block_type: str) -> list[str]:
    """Erzeugt die allgemeinen Formelzeilen für einen Zwischenblock."""
    if block_type == "weighted":
        return [
            r"\sum_{i=1}^{n}w_i=1",
            r"P_{Z,s}=\sum_{i=1}^{n}w_iP_{i,s}",
            r"R_{Z,p,s}=\sum_{i=1}^{n}w_iI_{i,p,s}P_{i,s}",
            r"I_{Z,p,s}=\frac{R_{Z,p,s}}{P_{Z,s}}",
        ]
    return [
        r"P_{Z,\mathrm{Av}}=\prod_{i=1}^{n}P_{i,\mathrm{Av}}",
        r"I_{Z,p,\mathrm{Av}}=\max_i(I_{i,p,\mathrm{Av}}),\quad R_{Z,p,\mathrm{Av}}=I_{Z,p,\mathrm{Av}}P_{Z,\mathrm{Av}}",
        r"P_{Z,s}=1-(1-P_{1,s})(1-P_{2,s}),\quad s\in\{\mathrm{Conf},\mathrm{Int},\mathrm{Au}\}",
        r"R_{Z,p,s}=I_{1,p,s}P_{1,s}(1-P_{2,s})+I_{2,p,s}(1-P_{1,s})P_{2,s}+\max(I_{1,p,s},I_{2,p,s})P_{1,s}P_{2,s}",
        r"I_{Z,p,s}=\frac{R_{Z,p,s}}{P_{Z,s}}",
    ]



def _technical_decomposition_math_lines(trace: dict[str, object]) -> list[str]:
    """Erzeugt die Formelzeilen einer technischen Probability-Zerlegung."""
    relation_type = str(trace["relation_type"])
    component_id = str(trace["component_id"])
    members = list(trace["members"])
    lines: list[str] = []

    for goal in GOAL_ORDER:
        goal_tex = _math_goal(goal)
        probabilities = [
            float(member["trace"]["probabilities"][goal])
            for member in members
        ]
        result = float(trace["probabilities"][goal])

        if relation_type == "weighted":
            expression = "+".join(
                f"{_math_decimal(float(member['weight']))}\\cdot"
                f"{_math_decimal(float(member['trace']['probabilities'][goal]))}"
                for member in members
            ) or "0"
        elif relation_type == "redundancy" and goal == "A":
            expression = r"\cdot".join(_math_decimal(value) for value in probabilities) or "0"
        else:
            product_terms = r"\cdot".join(
                f"(1-{_math_decimal(value)})" for value in probabilities
            ) or "1"
            expression = f"1-{product_terms}"

        lines.append(
            f"P_{{{component_id},{goal_tex}}}={expression}={_math_decimal(result)}"
        )

    return lines


def _block_calculation_math_lines(trace: dict[str, object]) -> list[str]:
    """Erzeugt die konkreten Rechenschritte eines Zwischenblocks."""
    block_type = str(trace["block_type"])
    goal = str(trace["goal"])
    goal_tex = _math_goal(goal)
    members = list(trace["members"])
    result = trace["result"]

    if block_type == "weighted":
        p_terms = "+".join(
            f"{_math_decimal(float(member['weight']))}\\cdot{_math_decimal(float(member['probability']))}"
            for member in members
        ) or "0"
        r_terms = "+".join(
            f"{_math_decimal(float(member['weight']))}\\cdot{_math_currency(float(member['impact']))}\\cdot{_math_decimal(float(member['probability']))}"
            for member in members
        ) or "0"
        return [
            f"P_{{Z,{goal_tex}}}={p_terms}",
            f"={_math_decimal(float(result['probability']))}={_math_percent(float(result['probability']))}",
            f"R_{{Z,p,{goal_tex}}}={r_terms}",
            f"={_math_currency(float(result['risk']))}",
            f"I_{{Z,p,{goal_tex}}}=\\frac{{{_math_currency(float(result['risk']))}}}{{{_math_decimal(float(result['probability']))}}}={_math_currency(float(result['impact']))}",
        ]

    if goal == "A":
        p_terms = r"\cdot".join(
            _math_decimal(float(member["probability"])) for member in members
        ) or "0"
        max_impact = max(float(member["impact"]) for member in members)
        return [
            f"P_{{Z,\\mathrm{{Av}}}}={p_terms}={_math_decimal(float(result['probability']))}={_math_percent(float(result['probability']))}",
            f"I_{{Z,p,\\mathrm{{Av}}}}=\\max_i(I_{{i,p,\\mathrm{{Av}}}})={_math_currency(max_impact)}",
            f"R_{{Z,p,\\mathrm{{Av}}}}={_math_currency(max_impact)}\\cdot{_math_decimal(float(result['probability']))}={_math_currency(float(result['risk']))}",
        ]

    if len(members) != 2:
        return [r"\mathrm{Redundanz\ fuer\ Conf/Int/Au\ benoetigt\ genau\ zwei\ Komponenten}"]

    first, second = members
    p1 = float(first["probability"])
    p2 = float(second["probability"])
    i1 = float(first["impact"])
    i2 = float(second["impact"])
    term1 = i1 * p1 * (1.0 - p2)
    term2 = i2 * (1.0 - p1) * p2
    term3 = max(i1, i2) * p1 * p2
    return [
        f"P_{{Z,{goal_tex}}}=1-(1-{_math_decimal(p1)})(1-{_math_decimal(p2)})",
        f"={_math_decimal(float(result['probability']))}={_math_percent(float(result['probability']))}",
        f"R_{{Z,p,{goal_tex}}}={_math_currency(term1)}+{_math_currency(term2)}+{_math_currency(term3)}={_math_currency(float(result['risk']))}",
        f"I_{{Z,p,{goal_tex}}}=\\frac{{{_math_currency(float(result['risk']))}}}{{{_math_decimal(float(result['probability']))}}}={_math_currency(float(result['impact']))}",
    ]


def _process_calculation_math_lines(
    process_id: str,
    goal: str,
    contributions: pd.DataFrame,
    result: dict[str, float],
) -> list[str]:
    """Erzeugt die konkreten Rechenschritte eines Prozessschritts."""
    goal_tex = _math_goal(goal)
    probabilities = contributions["probability"].astype(float).tolist()
    risks = contributions["risk"].astype(float).tolist()
    p_terms = r"\cdot".join(
        f"(1-{_math_decimal(p)})" for p in probabilities
    ) or "1"
    r_terms = "+".join(_math_currency(r) for r in risks) or r"0\,\mathrm{€}"
    return [
        f"P_{{{process_id},{goal_tex}}}=1-{p_terms}",
        f"={_math_decimal(float(result['probability']))}={_math_percent(float(result['probability']))}",
        f"R_{{{process_id},{goal_tex}}}={r_terms}={_math_currency(float(result['risk']))}",
        f"I_{{{process_id},{goal_tex}}}=\\frac{{{_math_currency(float(result['risk']))}}}{{{_math_decimal(float(result['probability']))}}}={_math_currency(float(result['impact']))}",
    ]


def _business_calculation_math_lines(
    goal: str,
    contributions: pd.DataFrame,
    result: dict[str, float],
) -> list[str]:
    """Erzeugt die Formelzeilen für die Berechnung auf Business-Ebene."""
    goal_tex = _math_goal(goal)
    probabilities = contributions["probability"].astype(float).tolist()
    risks = contributions["risk"].astype(float).tolist()
    p_terms = r"\cdot".join(
        f"(1-{_math_decimal(p)})" for p in probabilities
    ) or "1"
    r_terms = "+".join(_math_currency(r) for r in risks) or r"0\,\mathrm{€}"
    return [
        f"P_{{B,{goal_tex}}}=1-{p_terms}",
        f"={_math_decimal(float(result['probability']))}={_math_percent(float(result['probability']))}",
        f"R_{{B,{goal_tex}}}={r_terms}={_math_currency(float(result['risk']))}",
        f"I_{{B,{goal_tex}}}=\\frac{{{_math_currency(float(result['risk']))}}}{{{_math_decimal(float(result['probability']))}}}={_math_currency(float(result['impact']))}",
    ]


def _total_risk_calculation_math_lines(
    goal_results: pd.DataFrame,
    level: str,
) -> list[str]:
    """Liefert die allgemeine Formel, die vier Summanden und das Ergebnis für das PDF."""
    total = total_risk(goal_results)
    values = {
        goal: float(goal_results.loc[goal_results["goal"] == goal, "risk"].iloc[0])
        for goal in GOAL_ORDER
    }
    a, c, i, au = (_math_currency(values[goal]) for goal in GOAL_ORDER)
    return [
        (
            rf"R_{{{level},\mathrm{{Ges}}}}="
            rf"R_{{{level},\mathrm{{Av}}}}+R_{{{level},\mathrm{{Conf}}}}"
            rf"+R_{{{level},\mathrm{{Int}}}}+R_{{{level},\mathrm{{Au}}}}"
        ),
        f"=({a}+{c})+({i}+{au})",
        rf"\approx {_math_currency(total)}",
    ]


def _math_goal(goal: str) -> str:
    """Bereitet Schutzziel für die mathematische Darstellung auf."""
    return {"A": r"\mathrm{Av}", "C": r"\mathrm{Conf}", "I": r"\mathrm{Int}", "Au": r"\mathrm{Au}"}[goal]


def _math_decimal(value: float, digits: int = 6) -> str:
    """Bereitet einen Dezimalwert für die mathematische Darstellung auf."""
    number = f"{float(value):.{digits}f}".rstrip("0").rstrip(".") or "0"
    if "." in number:
        integer, fraction = number.split(".", 1)
        return f"{integer}{{,}}{fraction}"
    return number


def _math_percent(value: float) -> str:
    """Bereitet einen Prozentwert für die mathematische Darstellung auf."""
    number = f"{float(value) * 100:.4f}".rstrip("0").rstrip(".") or "0"
    if "." in number:
        integer, fraction = number.split(".", 1)
        number = f"{integer}{{,}}{fraction}"
    return number + r"\%"


def _math_currency(value: float) -> str:
    """Bereitet einen Geldbetrag für die mathematische Darstellung auf."""
    if pd.isna(value):
        return r"\mathrm{nicht\ ableitbar}"
    formatted = f"{float(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    formatted = formatted.replace(",", "{,}")
    return formatted + r"\,\mathrm{€}"

def _used_component_ids(
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
) -> list[str]:
    """Ermittelt die im Modell tatsächlich verwendeten Komponenten-IDs."""
    ids: list[str] = []
    if not direct_usages.empty:
        ids.extend(direct_usages["component_id"].astype(str).tolist())
    if not block_members.empty:
        ids.extend(block_members["component_id"].astype(str).tolist())
    return list(dict.fromkeys(ids))


def _ordered_process_entries(
    process_id: str,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
) -> list[tuple[str, str]]:
    """Liefert die Prozessschritte in ihrer fachlichen Reihenfolge."""
    rows: list[tuple[float, str, str]] = []
    usages = direct_usages.loc[
        direct_usages["process_id"].astype(str) == process_id
    ]
    for usage in usages.itertuples():
        rows.append((float(usage.sequence_order), "direct", str(usage.usage_id)))
    process_blocks = blocks.loc[
        blocks["process_id"].astype(str) == process_id
    ]
    for block in process_blocks.itertuples():
        rows.append((float(block.sequence_order), "block", str(block.block_id)))
    rows.sort(key=lambda item: (item[0], item[1], item[2]))
    return [(kind, identifier) for _, kind, identifier in rows]


def _header_footer(canvas, doc, business_name: str) -> None:
    """Zeichnet Kopf- und Fußbereich auf eine Seite des Berechnungsberichts."""
    canvas.saveState()
    page_width, page_height = PAGE_SIZE

    canvas.setStrokeColor(colors.HexColor("#D0D0D0"))
    canvas.line(MARGIN_X, page_height - 16 * mm, page_width - MARGIN_X, page_height - 16 * mm)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(colors.HexColor("#333333"))
    canvas.drawString(MARGIN_X, page_height - 12 * mm, "Berechnungen")
    canvas.setFont("Helvetica", 7.2)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawRightString(page_width - MARGIN_X, page_height - 12 * mm, business_name)

    canvas.setStrokeColor(colors.HexColor("#D0D0D0"))
    canvas.line(MARGIN_X, 10 * mm, page_width - MARGIN_X, 10 * mm)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(MARGIN_X, 6.5 * mm, business_name)
    canvas.drawRightString(page_width - MARGIN_X, 6.5 * mm, f"Seite {doc.page}")
    canvas.restoreState()


def _decimal(value: float, digits: int = 6) -> str:
    """Formatiert einen Dezimalwert für die Ausgabe."""
    text = f"{float(value):.{digits}f}".rstrip("0").rstrip(".")
    if not text:
        return "0"
    return text.replace(".", ",")


def _percent(value: float) -> str:
    """Formatiert einen Prozentwert für die Ausgabe."""
    return f"{float(value) * 100:.4f} %".replace(".", ",")


def _weight_percent(value: float) -> str:
    """Formatiert ein Gewicht als Prozentwert für den Bericht."""
    return f"{float(value) * 100:.2f} %".replace(".", ",")


def _currency(value: float) -> str:
    """Formatiert einen Geldbetrag für die Ausgabe."""
    if pd.isna(value):
        return "nicht ableitbar"
    formatted = f"{float(value):,.2f}"
    formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{formatted} EUR"
