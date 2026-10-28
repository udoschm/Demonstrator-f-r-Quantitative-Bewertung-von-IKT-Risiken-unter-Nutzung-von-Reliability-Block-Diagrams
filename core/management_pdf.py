"""Erzeugt die kompakte Management-Zusammenfassung als PDF.

Autor: Udo Schmidt
"""

from __future__ import annotations

from datetime import datetime
from math import fsum
from html import escape
from io import BytesIO

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.document_metadata import DOCUMENT_AUTHOR
from core.dashboard import GOAL_ORDER, business_dashboard_kpis, total_risk
from core.engine import calculate_process_contributions


PAGE_SIZE = landscape(A4)
PAGE_WIDTH, PAGE_HEIGHT = PAGE_SIZE
MARGIN_X = 14 * mm
MARGIN_TOP = 13 * mm
MARGIN_BOTTOM = 14 * mm

GOAL_LABELS = {
    "A": "Av – Availability",
    "C": "Conf – Confidentiality",
    "I": "Int – Integrity",
    "Au": "Au – Authenticity",
}


class _HorizontalBars(Flowable):
    """Zeichnet ein kompaktes horizontales Balkendiagramm für das Management-PDF."""

    def __init__(self, rows: list[tuple[str, float]], width: float, height: float = 112) -> None:
        """Initialisiert die Klasse mit den benötigten Ausgangswerten."""
        super().__init__()
        self.rows = rows
        self.width = width
        self.height = height

    def draw(self) -> None:
        """Zeichnet die horizontalen Balken der Management-Auswertung in das PDF."""
        if not self.rows:
            return

        canvas = self.canv
        label_w = min(95, self.width * 0.30)
        value_w = 66
        chart_x = label_w
        chart_w = max(40, self.width - label_w - value_w)
        row_h = self.height / max(1, len(self.rows))
        max_value = max(value for _, value in self.rows) or 1.0

        for index, (label, value) in enumerate(self.rows):
            y = self.height - ((index + 0.5) * row_h)
            bar_h = min(12, row_h * 0.42)
            bar_w = chart_w * max(0.0, float(value)) / max_value

            canvas.setFont("Helvetica", 7.8)
            canvas.setFillColor(colors.HexColor("#333333"))
            canvas.drawString(0, y - 2.5, label)

            canvas.setFillColor(colors.HexColor("#E5E7EB"))
            canvas.rect(chart_x, y - bar_h / 2, chart_w, bar_h, fill=1, stroke=0)
            canvas.setFillColor(colors.HexColor("#5B6573"))
            canvas.rect(chart_x, y - bar_h / 2, bar_w, bar_h, fill=1, stroke=0)

            canvas.setFillColor(colors.HexColor("#333333"))
            canvas.setFont("Helvetica", 7.5)
            canvas.drawRightString(self.width, y - 2.5, _currency(value))


# Kompakter Bericht mit den wichtigsten Business- und Prozesskennzahlen.
def export_management_summary_pdf(
    *,
    business_name: str,
    business: pd.DataFrame,
    processes: pd.DataFrame,
    business_contributions: pd.DataFrame,
    components: pd.DataFrame | None = None,
    direct_usages: pd.DataFrame | None = None,
    blocks: pd.DataFrame | None = None,
    block_members: pd.DataFrame | None = None,
) -> bytes:
    """Erzeugt das Management-PDF mit den kompakten Inhalten der Webansicht."""
    if business.empty:
        raise ValueError("Keine Businesswerte für den Management-Summary vorhanden.")

    kpis = business_dashboard_kpis(business, processes)
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=PAGE_SIZE,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP + 8 * mm,
        bottomMargin=MARGIN_BOTTOM,
        title="Management Summary",
        author=DOCUMENT_AUTHOR,
        creator=DOCUMENT_AUTHOR,
        producer=DOCUMENT_AUTHOR,
    )

    styles = _styles()
    story: list[object] = []
    title = business_name.strip() or "Businessobjekt"

    story.extend(
        [
            Paragraph("Management Summary", styles["title"]),
            Paragraph(escape(title), styles["business"]),
            Paragraph(
                f"Stand: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
                styles["meta"],
            ),
            Spacer(1, 10),
            _section_heading("Management-Übersicht", styles),
            _kpi_table(kpis, styles),
            Spacer(1, 12),
            _section_heading("Businesswerte", styles),
            _business_web_summary(business, styles),
            PageBreak(),
            _section_heading("Prozessübersicht", styles),
            _process_risk_matrix(processes, styles),
            Spacer(1, 12),
            _section_heading("Prozessdetails", styles),
        ]
    )
    story.extend(
        _process_detail_summary(
            processes=processes,
            components=components,
            direct_usages=direct_usages,
            blocks=blocks,
            block_members=block_members,
            styles=styles,
        )
    )

    doc.build(
        story,
        onFirstPage=lambda c, d: _header_footer(c, d, title),
        onLaterPages=lambda c, d: _header_footer(c, d, title),
    )
    return buffer.getvalue()


def _styles() -> dict[str, ParagraphStyle]:
    """Definiert die Formatvorlagen für den jeweiligen PDF-Bericht."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "MgmtTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=24,
            textColor=colors.HexColor("#171717"),
            spaceAfter=2,
            alignment=TA_LEFT,
        ),
        "business": ParagraphStyle(
            "MgmtBusiness",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=11.5,
            leading=14,
            textColor=colors.HexColor("#333333"),
        ),
        "meta": ParagraphStyle(
            "MgmtMeta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=9,
            textColor=colors.HexColor("#666666"),
        ),
        "section": ParagraphStyle(
            "MgmtSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=14,
            textColor=colors.HexColor("#171717"),
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "MgmtBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=10.2,
            textColor=colors.HexColor("#333333"),
        ),
        "small": ParagraphStyle(
            "MgmtSmall",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.4,
            leading=9,
            textColor=colors.HexColor("#333333"),
        ),
        "note": ParagraphStyle(
            "MgmtNote",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.2,
            leading=9.2,
            leftIndent=7,
            rightIndent=7,
            borderPadding=6,
            backColor=colors.HexColor("#F4F4F5"),
            textColor=colors.HexColor("#4B4B4B"),
        ),
        "kpi_label": ParagraphStyle(
            "MgmtKpiLabel",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.1,
            leading=8.4,
            textColor=colors.HexColor("#666666"),
        ),
        "kpi_value": ParagraphStyle(
            "MgmtKpiValue",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=14,
            textColor=colors.HexColor("#171717"),
        ),
        "kpi_detail": ParagraphStyle(
            "MgmtKpiDetail",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=6.8,
            leading=8,
            textColor=colors.HexColor("#666666"),
        ),
    }


def _section_heading(text: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    """Erzeugt Überschrift für den Berechnungsbericht."""
    return Paragraph(escape(text), styles["section"])


def _kpi_table(kpis: dict[str, object], styles: dict[str, ParagraphStyle]) -> Table:
    """Erzeugt vier Schutzzielkarten und den jährlichen Gesamtrisikowert."""
    goal_risks = dict(kpis.get("goal_risks", {}))
    cards = [
        _kpi_card(
            GOAL_LABELS[goal],
            _currency(float(goal_risks.get(goal, 0.0))),
            "Business-Risikowert",
            styles,
        )
        for goal in GOAL_ORDER
    ]

    total_card = _kpi_card(
        "Gesamtrisikowert pro Jahr",
        _currency(float(kpis["total_risk"])),
        "Summe der vier Schutzzielrisiken",
        styles,
    )
    table = Table(
        [cards, [total_card, "", "", ""]],
        colWidths=[(PAGE_WIDTH - 2 * MARGIN_X - 9) / 4] * 4,
        style=[("SPAN", (0, 1), (3, 1))],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.45, colors.HexColor("#D7D7D7")),
                ("INNERGRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#D7D7D7")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FAFAFA")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def _kpi_card(
    label: str,
    value: str,
    detail: str,
    styles: dict[str, ParagraphStyle],
) -> list[Paragraph]:
    """Erzeugt eine KPI-Karte für die Management-Zusammenfassung."""
    return [
        Paragraph(escape(label), styles["kpi_label"]),
        Paragraph(escape(value), styles["kpi_value"]),
        Paragraph(escape(detail), styles["kpi_detail"]),
    ]


def _business_web_summary(
    business: pd.DataFrame,
    styles: dict[str, ParagraphStyle],
) -> Table:
    """Erzeugt eine kurze Zusammenfassung der Businesswerte für den Managementbericht."""
    ordered = _ordered_business(business)
    risk_rows = [
        (GOAL_LABELS.get(str(row.goal), str(row.goal)), float(row.risk))
        for row in ordered.itertuples()
    ]
    col_w = (PAGE_WIDTH - 2 * MARGIN_X - 10) / 2
    chart = [
        Paragraph("Risikowert je Schutzziel", styles["small"]),
        Spacer(1, 4),
        _HorizontalBars(risk_rows, col_w - 12, 105),
    ]
    table_data: list[list[object]] = [["Schutzziel", "Probability", "Impact", "Risikowert"]]
    for row in ordered.itertuples():
        table_data.append(
            [
                Paragraph(escape(GOAL_LABELS.get(str(row.goal), str(row.goal))), styles["small"]),
                _percent(float(row.probability)),
                _currency(float(row.impact)),
                _currency(float(row.risk)),
            ]
        )
    table_data.append([
        Paragraph("<b>Gesamtrisikowert/Jahr</b>", styles["small"]),
        "–", "–", _currency(total_risk(ordered)),
    ])
    table = Table(
        table_data,
        colWidths=[46 * mm, 22 * mm, 29 * mm, 29 * mm],
        repeatRows=1,
    )
    table.setStyle(_table_style(font_size=6.4))
    wrapper = Table([[chart, table]], colWidths=[col_w, col_w])
    wrapper.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return wrapper


def _process_risk_matrix(
    processes: pd.DataFrame,
    styles: dict[str, ParagraphStyle],
) -> Table:
    """Verarbeitet Risiko matrix."""
    if processes.empty:
        return Table([["Keine Prozesswerte vorhanden."]])

    process_rows = processes[["process_id", "process_name"]].drop_duplicates()
    data: list[list[object]] = [["Prozess", *[GOAL_LABELS[g] for g in GOAL_ORDER], "Gesamt/Jahr"]]
    raw_values: list[list[float]] = []

    for process in process_rows.itertuples():
        row_values: list[float] = []
        display: list[object] = [
            Paragraph(
                f"<b>{escape(str(process.process_id))}</b> · "
                f"{escape(_shorten(str(process.process_name), 42))}",
                styles["small"],
            )
        ]
        for goal in GOAL_ORDER:
            match = processes.loc[
                (processes["process_id"].astype(str) == str(process.process_id))
                & (processes["goal"].astype(str) == goal)
            ]
            value = float(match.iloc[0]["risk"]) if not match.empty else 0.0
            row_values.append(value)
            display.append(_currency(value))
        display.append(_currency(fsum(row_values)))
        raw_values.append(row_values)
        data.append(display)

    table = Table(
        data,
        colWidths=[80 * mm, 28 * mm, 28 * mm, 28 * mm, 28 * mm, 35 * mm],
        repeatRows=1,
    )
    commands = list(_table_style(font_size=7.0).getCommands())
    max_value = max((v for row in raw_values for v in row), default=0.0) or 1.0
    for row_index, row_values in enumerate(raw_values, start=1):
        for col_index, value in enumerate(row_values, start=1):
            intensity = min(1.0, max(0.0, value / max_value))
            shade = int(248 - 72 * intensity)
            commands.append(
                ("BACKGROUND", (col_index, row_index), (col_index, row_index), colors.Color(shade/255, shade/255, shade/255))
            )
    table.setStyle(TableStyle(commands))
    return table


def _process_detail_summary(
    *,
    processes: pd.DataFrame,
    components: pd.DataFrame | None,
    direct_usages: pd.DataFrame | None,
    blocks: pd.DataFrame | None,
    block_members: pd.DataFrame | None,
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    """Erzeugt eine kurze Zusammenfassung der wichtigsten Prozessrisiken."""
    if processes.empty:
        return [Paragraph("Keine Prozesswerte vorhanden.", styles["small"])]

    model_available = all(
        isinstance(frame, pd.DataFrame)
        for frame in (components, direct_usages, blocks, block_members)
    )
    process_rows = processes[["process_id", "process_name"]].drop_duplicates()
    content: list[object] = []

    for goal_index, goal in enumerate(GOAL_ORDER):
        if goal_index:
            content.append(Spacer(1, 7))
        content.append(Paragraph(GOAL_LABELS[goal], styles["small"]))
        rows: list[list[object]] = [["Prozess", "Risikowert", "Stärkster Beitrag", "Beitrag", "Anteil"]]

        for process in process_rows.itertuples():
            process_id = str(process.process_id)
            match = processes.loc[
                (processes["process_id"].astype(str) == process_id)
                & (processes["goal"].astype(str) == goal)
            ]
            if match.empty:
                continue
            risk = float(match.iloc[0]["risk"])
            strongest_label = "-"
            strongest_risk = 0.0
            share = 0.0

            if model_available:
                contributions = calculate_process_contributions(
                    process_id,
                    components,
                    direct_usages,
                    blocks,
                    block_members,
                )
                contributions = contributions.loc[contributions["goal"] == goal]
                if not contributions.empty:
                    strongest = contributions.loc[contributions["risk"].astype(float).idxmax()]
                    strongest_label = f"{strongest['element_id']} · {_shorten(str(strongest['element_name']), 24)}"
                    strongest_risk = float(strongest["risk"])
                    share = strongest_risk / risk if risk > 0 else 0.0

            rows.append(
                [
                    Paragraph(
                        f"<b>{escape(process_id)}</b> · {escape(_shorten(str(process.process_name), 34))}",
                        styles["small"],
                    ),
                    _currency(risk),
                    strongest_label,
                    _currency(strongest_risk),
                    _percent(share),
                ]
            )

        table = Table(
            rows,
            colWidths=[78 * mm, 28 * mm, 58 * mm, 28 * mm, 23 * mm],
            repeatRows=1,
        )
        table.setStyle(_table_style(font_size=6.5))
        content.append(table)

    return content


def _table_style(font_size: float = 7.7) -> TableStyle:
    """Erzeugt Darstellung für die Tabellendarstellung."""
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECEDEF")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#202020")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), font_size),
            ("LEADING", (0, 0), (-1, -1), font_size + 1.8),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D9D9D9")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ]
    )


def _header_footer(canvas, doc, business_name: str) -> None:
    """Erzeugt Fußzeile für Kopf- und Fußbereich."""
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#D8D8D8"))
    canvas.setLineWidth(0.5)
    canvas.line(MARGIN_X, PAGE_HEIGHT - 12 * mm, PAGE_WIDTH - MARGIN_X, PAGE_HEIGHT - 12 * mm)
    canvas.setFont("Helvetica", 7.2)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(MARGIN_X, PAGE_HEIGHT - 9.4 * mm, "IKT-Risikobewertung")
    canvas.drawRightString(PAGE_WIDTH - MARGIN_X, PAGE_HEIGHT - 9.4 * mm, "Management Summary")

    canvas.line(MARGIN_X, 9 * mm, PAGE_WIDTH - MARGIN_X, 9 * mm)
    canvas.drawString(MARGIN_X, 5.8 * mm, _shorten(business_name, 86))
    canvas.drawRightString(PAGE_WIDTH - MARGIN_X, 5.8 * mm, f"Seite {doc.page}")
    canvas.restoreState()


def _ordered_business(business: pd.DataFrame) -> pd.DataFrame:
    """Liefert die Businesswerte in der vorgesehenen Reihenfolge."""
    ordered = business.copy()
    ordered["_order"] = ordered["goal"].map(
        {goal: index for index, goal in enumerate(GOAL_ORDER)}
    )
    return ordered.sort_values("_order").drop(columns="_order")


def _currency(value: float) -> str:
    """Formatiert einen Geldbetrag für die Ausgabe."""
    if pd.isna(value):
        return "nicht ableitbar"
    return f"{value:,.2f} EUR".replace(",", "X").replace(".", ",").replace("X", ".")


def _percent(value: float) -> str:
    """Formatiert einen Prozentwert für die Ausgabe."""
    return f"{value * 100:.4f} %".replace(".", ",")


def _shorten(value: str, maximum: int) -> str:
    """Kürzt längere Texte auf die für den PDF-Bericht vorgesehene Länge."""
    clean = " ".join(str(value).split())
    if len(clean) <= maximum:
        return clean
    return clean[: maximum - 3].rstrip() + "..."
