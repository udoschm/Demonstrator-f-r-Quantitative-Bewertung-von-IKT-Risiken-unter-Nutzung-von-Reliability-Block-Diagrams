"""Erzeugt die mehrstufige RBD-Darstellung des Projekts als PDF.

Autor: Udo Schmidt
"""

from __future__ import annotations

from io import BytesIO
from math import ceil

import pandas as pd
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from core.document_metadata import apply_reportlab_canvas_metadata
from core.technical import technical_children, technical_decomposition_postorder, technical_relation_label
from core.engine import GOALS, calculate_block, calculate_business_results, calculate_direct_usage, calculate_process_results, component_probability


PAGE_SIZE = landscape(A4)
PAGE_WIDTH, PAGE_HEIGHT = PAGE_SIZE
MARGIN_X = 28
HEADER_Y = PAGE_HEIGHT - 30
CONTENT_TOP = PAGE_HEIGHT - 70
FOOTER_Y = 18
GOAL_ORDER = ["A", "C", "I", "Au"]
GOAL_SHORT_LABELS = {"A": "Av", "C": "Conf", "I": "Int", "Au": "Au"}


class _PdfWriter:
    """Kapselt die Hilfsfunktionen für den seitenweisen Aufbau des RBD-PDFs."""
    def __init__(self, business_name: str) -> None:
        """Initialisiert die Klasse mit den benötigten Ausgangswerten."""
        self.buffer = BytesIO()
        self.canvas = canvas.Canvas(self.buffer, pagesize=PAGE_SIZE)
        apply_reportlab_canvas_metadata(self.canvas, title="RBD Export")
        self.business_name = business_name.strip() or "Businessobjekt"
        self.page_number = 0

    def new_page(self, title: str, subtitle: str | None = None) -> None:
        """Legt eine neue PDF-Seite an und bereitet deren Grundlayout vor."""
        if self.page_number:
            self.canvas.showPage()
        self.page_number += 1
        self.canvas.setFont("Helvetica-Bold", 14)
        self.canvas.drawString(MARGIN_X, HEADER_Y, title)
        self.canvas.setFont("Helvetica", 8.5)
        self.canvas.setFillGray(0.35)
        self.canvas.drawRightString(PAGE_WIDTH - MARGIN_X, HEADER_Y, "RBD Export")
        if subtitle:
            self.canvas.setFont("Helvetica", 8.5)
            self.canvas.drawString(MARGIN_X, HEADER_Y - 16, subtitle)
        self.canvas.setStrokeGray(0.75)
        self.canvas.line(MARGIN_X, HEADER_Y - 25, PAGE_WIDTH - MARGIN_X, HEADER_Y - 25)
        self.canvas.setFillGray(0)

    def footer(self) -> None:
        """Zeichnet die Fußzeile auf die aktuelle PDF-Seite."""
        self.canvas.setStrokeGray(0.82)
        self.canvas.line(MARGIN_X, FOOTER_Y + 8, PAGE_WIDTH - MARGIN_X, FOOTER_Y + 8)
        self.canvas.setFont("Helvetica", 7.5)
        self.canvas.setFillGray(0.38)
        self.canvas.drawString(MARGIN_X, FOOTER_Y, self.business_name)
        self.canvas.drawRightString(PAGE_WIDTH - MARGIN_X, FOOTER_Y, f"Seite {self.page_number}")
        self.canvas.setFillGray(0)

    def finish(self) -> bytes:
        """Schließt den PDF-Export ab und liefert die erzeugten PDF-Daten."""
        self.canvas.save()
        return self.buffer.getvalue()


# Der Export baut das RBD stufenweise aus Business-, Prozess- und Detailseiten auf.
def export_rbd_pdf(
    *,
    business_name: str,
    processes: pd.DataFrame,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_decompositions: pd.DataFrame | None = None,
    technical_members: pd.DataFrame | None = None,
) -> bytes:
    """Erzeugt einen vollständigen, monochromen PDF-Export des RBD-Modells."""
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

    pdf = _PdfWriter(business_name)
    _draw_business_page(pdf, business_results)
    _draw_process_chain_pages(pdf, processes, process_results)

    ordered_processes = processes.sort_values("sort_order").reset_index(drop=True)
    for _, process in ordered_processes.iterrows():
        _draw_process_detail_pages(
            pdf,
            process=process,
            components=components,
            direct_usages=direct_usages,
            blocks=blocks,
            block_members=block_members,
        )

    _draw_technical_detail_pages(
        pdf,
        components=components,
        direct_usages=direct_usages,
        block_members=block_members,
        technical_decompositions=technical_decompositions,
        technical_members=technical_members,
    )

    return pdf.finish()


def _draw_business_page(pdf: _PdfWriter, business_results: pd.DataFrame) -> None:
    """Zeichnet die Business-Ebene als eigene Seite im RBD-PDF."""
    pdf.new_page(
        "Businessobjektebene",
        "Aggregierte Bewertung des betrachteten Businessobjekts.",
    )
    values = _rows_to_values(business_results)
    card_width = 350
    card_height = 148
    x = (PAGE_WIDTH - card_width) / 2
    y = (CONTENT_TOP - card_height + FOOTER_Y + 35) / 2
    _draw_value_card(
        pdf.canvas,
        x,
        y,
        card_width,
        card_height,
        pdf.business_name,
        "Businessobjekt",
        values,
    )
    pdf.footer()


def _draw_process_chain_pages(
    pdf: _PdfWriter,
    processes: pd.DataFrame,
    process_results: pd.DataFrame,
) -> None:
    """Zeichnet Prozess chain Seiten in den PDF-Export."""
    ordered = processes.sort_values("sort_order").reset_index(drop=True)
    per_page = 2
    chunks = [ordered.iloc[i : i + per_page] for i in range(0, len(ordered), per_page)] or [ordered]
    total_parts = len(chunks)

    for page_index, chunk in enumerate(chunks, start=1):
        suffix = f" - Teil {page_index}/{total_parts}" if total_parts > 1 else ""
        pdf.new_page(
            f"Prozessebene{suffix}",
            "Fachliche Prozesskette mit den aggregierten Prozesswerten.",
        )

        is_first = page_index == 1
        is_last = page_index == total_parts
        card_w = 220
        card_h = 144
        terminal_w = 36
        connector_w = 34
        continuation_w = 58

        # Start gibt es nur auf Teil 1, Ende nur auf dem letzten Teil.
        # Dazwischen zeigen Fortsetzungsmarker, dass dieselbe Kette weiterläuft.
        left_w = terminal_w if is_first else continuation_w
        right_w = terminal_w if is_last else continuation_w
        total_w = left_w + right_w + len(chunk) * card_w + (len(chunk) + 1) * connector_w
        x = max(MARGIN_X, (PAGE_WIDTH - total_w) / 2)
        center_y = 285

        if is_first:
            _draw_terminal(pdf.canvas, x + terminal_w / 2, center_y, "Start")
            x += terminal_w
        else:
            _draw_continuation(pdf.canvas, x, center_y, continuation_w, direction="in")
            x += continuation_w

        for _, process in chunk.iterrows():
            _draw_arrow(pdf.canvas, x + 2, center_y, x + connector_w - 3, center_y)
            x += connector_w
            process_id = str(process["process_id"])
            values = _rows_to_values(
                process_results.loc[process_results["process_id"].astype(str) == process_id]
            )
            _draw_value_card(
                pdf.canvas,
                x,
                center_y - card_h / 2,
                card_w,
                card_h,
                f"{process_id} - {str(process['name'])}",
                "Prozess",
                values,
            )
            x += card_w

        _draw_arrow(pdf.canvas, x + 2, center_y, x + connector_w - 3, center_y)
        x += connector_w

        if is_last:
            _draw_terminal(pdf.canvas, x + terminal_w / 2, center_y, "Ende")
        else:
            _draw_continuation(pdf.canvas, x, center_y, continuation_w, direction="out")

        pdf.footer()


def _draw_process_detail_pages(
    pdf: _PdfWriter,
    *,
    process: pd.Series,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> None:
    """Zeichnet Prozess detail Seiten in den PDF-Export."""
    process_id = str(process["process_id"])
    entries = _ordered_process_entries(process_id, direct_usages, blocks)
    stages = [
        _build_stage(entry_type, entry_id, components, direct_usages, blocks, block_members)
        for entry_type, entry_id in entries
    ]
    stages = [stage for stage in stages if stage is not None]

    chunks = _chunk_stages(stages, max_width=PAGE_WIDTH - 2 * MARGIN_X - 105)
    if not chunks:
        chunks = [[]]

    total_parts = len(chunks)
    for part_index, chunk in enumerate(chunks, start=1):
        suffix = f" - Teil {part_index}/{total_parts}" if total_parts > 1 else ""
        pdf.new_page(
            f"Technische Ebene: {process_id}{suffix}",
            str(process["name"]),
        )

        is_first = part_index == 1
        is_last = part_index == total_parts
        center_y = 287
        terminal_w = 34
        connector_w = 32
        continuation_w = 58
        stage_width_sum = sum(stage["width"] for stage in chunk)
        left_w = terminal_w if is_first else continuation_w
        right_w = terminal_w if is_last else continuation_w
        total_w = left_w + right_w + stage_width_sum + (len(chunk) + 1) * connector_w
        x = max(MARGIN_X, (PAGE_WIDTH - total_w) / 2)

        if is_first:
            _draw_terminal(pdf.canvas, x + terminal_w / 2, center_y, "Start")
            x += terminal_w
        else:
            _draw_continuation(pdf.canvas, x, center_y, continuation_w, direction="in")
            x += continuation_w

        for stage in chunk:
            _draw_arrow(pdf.canvas, x + 2, center_y, x + connector_w - 3, center_y)
            x += connector_w
            if stage["type"] == "direct":
                _draw_direct_stage(pdf.canvas, x, center_y, stage)
            else:
                _draw_block_stage(pdf.canvas, x, center_y, stage)
            x += stage["width"]

        _draw_arrow(pdf.canvas, x + 2, center_y, x + connector_w - 3, center_y)
        x += connector_w

        if is_last:
            _draw_terminal(pdf.canvas, x + terminal_w / 2, center_y, "Ende")
        else:
            _draw_continuation(pdf.canvas, x, center_y, continuation_w, direction="out")

        pdf.footer()



def _draw_technical_detail_pages(
    pdf: _PdfWriter,
    *,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    block_members: pd.DataFrame,
    technical_decompositions: pd.DataFrame,
    technical_members: pd.DataFrame,
) -> None:
    """Zeichnet die technischen Zerlegungen als zusätzliche RBD-Ebene."""
    root_ids: list[str] = []
    if not direct_usages.empty:
        root_ids.extend(direct_usages["component_id"].astype(str).tolist())
    if not block_members.empty:
        root_ids.extend(block_members["component_id"].astype(str).tolist())
    root_ids = list(dict.fromkeys(root_ids))

    ordered_parents = technical_decomposition_postorder(
        root_ids,
        technical_decompositions,
        technical_members,
    )
    for parent_id in ordered_parents:
        decomposition_rows = technical_decompositions.loc[
            technical_decompositions["parent_component_id"].astype(str) == parent_id
        ]
        if decomposition_rows.empty:
            continue
        relation_type = str(decomposition_rows.iloc[0]["relation_type"])
        members = technical_children(parent_id, technical_members)
        chunks = [members.iloc[i : i + 6] for i in range(0, len(members), 6)] or [members]

        for part_index, chunk in enumerate(chunks, start=1):
            suffix = f" - Teil {part_index}/{len(chunks)}" if len(chunks) > 1 else ""
            parent_rows = components.loc[
                components["component_id"].astype(str) == parent_id
            ]
            if parent_rows.empty:
                continue
            parent = parent_rows.iloc[0]

            pdf.new_page(
                f"Technische Detailebene: {parent_id}{suffix}",
                f"{str(parent['name'])} - {technical_relation_label(relation_type)}",
            )

            c = pdf.canvas
            parent_w = 270
            parent_h = 112
            parent_x = (PAGE_WIDTH - parent_w) / 2
            parent_y = 382
            _draw_probability_card(
                c,
                parent_x,
                parent_y,
                parent_w,
                parent_h,
                f"{parent_id} - {str(parent['name'])}",
                "Berechnete Probability des übergeordneten Bausteins",
                parent,
            )

            relation_y = 349
            c.setFont("Helvetica-Bold", 8)
            c.drawCentredString(
                PAGE_WIDTH / 2,
                relation_y,
                technical_relation_label(relation_type),
            )
            c.setFont("Helvetica", 6.5)
            c.setFillGray(0.42)
            c.drawCentredString(
                PAGE_WIDTH / 2,
                relation_y - 11,
                "Probability wird aus den Unterkomponenten bestimmt",
            )
            c.setFillGray(0)

            child_w = 205
            child_h = 92
            gap_x = 22
            gap_y = 24
            columns = min(3, max(1, len(chunk)))
            total_width = columns * child_w + (columns - 1) * gap_x
            start_x = (PAGE_WIDTH - total_width) / 2
            top_y = 235

            child_centers: list[tuple[float, float]] = []
            for index, (_, member) in enumerate(chunk.iterrows()):
                col = index % 3
                row = index // 3
                x = start_x + col * (child_w + gap_x)
                y = top_y - row * (child_h + gap_y)
                child_id = str(member["child_component_id"])
                child_rows = components.loc[
                    components["component_id"].astype(str) == child_id
                ]
                if child_rows.empty:
                    continue
                child = child_rows.iloc[0]
                meta = "Unterkomponente"
                if relation_type == "weighted" and pd.notna(member.get("weight")):
                    meta += f" | Gewicht {_fmt_probability(float(member['weight']))}"
                if str(child.get("probability_mode", "direct")) == "derived":
                    meta += " | aus weiterer Zerlegung"
                _draw_probability_card(
                    c,
                    x,
                    y,
                    child_w,
                    child_h,
                    f"{child_id} - {str(child['name'])}",
                    meta,
                    child,
                    compact=True,
                )
                child_centers.append((x + child_w / 2, y + child_h))

            # Einfache Baumverbindung zwischen den Unterkomponenten und dem Ergebnis.
            if child_centers:
                branch_y = 320
                parent_center = PAGE_WIDTH / 2
                c.setStrokeGray(0.55)
                c.line(parent_center, parent_y, parent_center, branch_y)
                min_x = min(cx for cx, _ in child_centers)
                max_x = max(cx for cx, _ in child_centers)
                c.line(min_x, branch_y, max_x, branch_y)
                for child_center, child_top in child_centers:
                    c.line(child_center, branch_y, child_center, child_top)
                c.setStrokeGray(0)

            pdf.footer()


def _draw_probability_card(
    c: canvas.Canvas,
    x: float,
    y: float,
    width: float,
    height: float,
    title: str,
    meta: str,
    component: pd.Series,
    *,
    compact: bool = False,
) -> None:
    """Zeichnet eine Probability-Karte ohne prozessbezogenen Impact."""
    c.setStrokeGray(0.5)
    c.roundRect(x, y, width, height, 5, stroke=1, fill=0)
    title_size = 7.3 if compact else 8.8
    c.setFont("Helvetica-Bold", title_size)
    c.drawString(x + 7, y + height - 14, _fit_text(c, title, width - 14, title_size))
    meta_size = 5.8 if compact else 6.5
    c.setFont("Helvetica", meta_size)
    c.setFillGray(0.4)
    c.drawString(x + 7, y + height - 25, _fit_text(c, meta, width - 14, meta_size))
    c.setFillGray(0)

    table_y = y + height - 36
    c.setStrokeGray(0.78)
    c.line(x + 5, table_y, x + width - 5, table_y)
    c.setStrokeGray(0)
    row_h = 12 if compact else 14
    font_size = 6.1 if compact else 6.8
    c.setFont("Helvetica", font_size)
    for index, goal in enumerate(GOAL_ORDER):
        row_y = table_y - 11 - index * row_h
        c.drawString(x + 7, row_y, GOAL_SHORT_LABELS[goal])
        c.drawRightString(
            x + width - 7,
            row_y,
            _fmt_probability(component_probability(component, goal), digits=2),
        )


def _build_stage(
    entry_type: str,
    entry_id: str,
    components: pd.DataFrame,
    direct_usages: pd.DataFrame,
    blocks: pd.DataFrame,
    block_members: pd.DataFrame,
) -> dict | None:
    """Bereitet ein Modellierungselement als RBD-Stufe für den PDF-Export auf."""
    if entry_type == "direct":
        rows = direct_usages.loc[direct_usages["usage_id"].astype(str) == str(entry_id)]
        if rows.empty:
            return None
        usage = rows.iloc[0]
        component_id = str(usage["component_id"])
        component_rows = components.loc[components["component_id"].astype(str) == component_id]
        if component_rows.empty:
            return None
        component = component_rows.iloc[0]
        return {
            "type": "direct",
            "width": 210,
            "title": f"{component_id} - {str(component['name'])}",
            "meta": "Technischer Baustein",
            "values": calculate_direct_usage(usage, components),
        }

    block_rows = blocks.loc[blocks["block_id"].astype(str) == str(entry_id)]
    if block_rows.empty:
        return None
    block = block_rows.iloc[0]
    block_id = str(block["block_id"])
    members = block_members.loc[block_members["block_id"].astype(str) == block_id].copy()
    member_data: list[dict] = []
    for _, member in members.iterrows():
        component_id = str(member["component_id"])
        component_rows = components.loc[components["component_id"].astype(str) == component_id]
        if component_rows.empty:
            continue
        component = component_rows.iloc[0]
        meta = "Blockmitglied"
        if str(block["block_type"]) == "weighted" and pd.notna(member.get("weight")):
            meta += f" | Gewicht {_fmt_probability(float(member['weight']))}"
        member_data.append(
            {
                "title": f"{component_id} - {str(component['name'])}",
                "meta": meta,
                "values": _member_values(member, component),
            }
        )

    rows = max(1, ceil(len(member_data) / 2))
    group_height = 44 + rows * 80 + 112
    return {
        "type": "block",
        "width": 360,
        "height": min(group_height, 475),
        "block_id": block_id,
        "title": str(block["name"]),
        "block_type": str(block["block_type"]),
        "members": member_data,
        "result": calculate_block(block_id, components, blocks, block_members),
    }


def _chunk_stages(stages: list[dict], *, max_width: float) -> list[list[dict]]:
    """Teilt RBD-Stufen passend auf mehrere PDF-Seiten auf."""
    chunks: list[list[dict]] = []
    current: list[dict] = []
    used = 0.0
    connector_w = 32
    for stage in stages:
        required = stage["width"] + connector_w
        if current and used + required > max_width:
            chunks.append(current)
            current = []
            used = 0.0
        current.append(stage)
        used += required
    if current:
        chunks.append(current)
    return chunks


def _draw_direct_stage(c: canvas.Canvas, x: float, center_y: float, stage: dict) -> None:
    """Zeichnet eine direkt verwendete Komponente als RBD-Stufe."""
    h = 144
    _draw_value_card(
        c,
        x,
        center_y - h / 2,
        stage["width"],
        h,
        stage["title"],
        stage["meta"],
        stage["values"],
    )


def _draw_block_stage(c: canvas.Canvas, x: float, center_y: float, stage: dict) -> None:
    """Zeichnet einen Zwischenblock mit seinen Mitgliedern im RBD-PDF."""
    group_w = stage["width"]
    group_h = stage["height"]
    y = center_y - group_h / 2

    c.saveState()
    c.setDash(3, 3)
    c.setStrokeGray(0.45)
    c.roundRect(x, y, group_w, group_h, 6, stroke=1, fill=0)
    c.restoreState()

    type_label = "Gewichteter Anteil" if stage["block_type"] == "weighted" else "Redundanz"
    c.setFont("Helvetica-Bold", 9)
    c.drawString(x + 9, y + group_h - 17, _fit_text(c, f"{stage['block_id']} - {stage['title']}", group_w - 18, 9))
    c.setFont("Helvetica", 7.2)
    c.setFillGray(0.38)
    c.drawString(x + 9, y + group_h - 29, type_label)
    c.setFillGray(0)

    member_w = 165
    member_h = 72
    gap_x = 10
    gap_y = 8
    members_top = y + group_h - 45

    for index, member in enumerate(stage["members"]):
        col = index % 2
        row = index // 2
        member_x = x + 10 + col * (member_w + gap_x)
        member_y = members_top - member_h - row * (member_h + gap_y)
        _draw_compact_card(c, member_x, member_y, member_w, member_h, member["title"], member["meta"], member["values"])

    member_rows = max(1, ceil(len(stage["members"]) / 2))
    result_h = 96
    result_y = y + 10
    result_w = group_w - 20
    if member_rows * (member_h + gap_y) + 45 + result_h + 10 > group_h:
        result_h = 86
    _draw_value_card(
        c,
        x + 10,
        result_y,
        result_w,
        result_h,
        f"{stage['block_id']} - {stage['title']}",
        "Berechneter Z-Block",
        stage["result"],
        compact=True,
    )


def _draw_value_card(
    c: canvas.Canvas,
    x: float,
    y: float,
    width: float,
    height: float,
    title: str,
    meta: str,
    values: dict[str, dict[str, float]],
    *,
    compact: bool = False,
) -> None:
    """Zeichnet eine Wertekarte mit den Schutzzielwerten in das RBD-PDF."""
    c.setStrokeGray(0.45)
    c.roundRect(x, y, width, height, 5, stroke=1, fill=0)

    title_size = 8.2 if compact else 9.2
    c.setFont("Helvetica-Bold", title_size)
    c.drawString(x + 7, y + height - 14, _fit_text(c, title, width - 14, title_size))
    c.setFont("Helvetica", 6.4 if compact else 7)
    c.setFillGray(0.38)
    c.drawString(x + 7, y + height - 25, _fit_text(c, meta, width - 14, 6.4 if compact else 7))
    c.setFillGray(0)

    table_top = y + height - 34
    c.setStrokeGray(0.75)
    c.line(x + 5, table_top, x + width - 5, table_top)

    left = x + 7
    impact_x = x + width * 0.57
    prob_x = x + width * 0.78
    risk_x = x + width - 7
    header_y = table_top - 11
    header_size = 5.8 if compact else 6.3
    c.setFont("Helvetica-Bold", header_size)
    c.setFillGray(0.35)
    c.drawString(left, header_y, "Schutzziel")
    c.drawRightString(impact_x, header_y, "Impact")
    c.drawRightString(prob_x, header_y, "Probability")
    c.drawRightString(risk_x, header_y, "Risikowert")
    c.setFillGray(0)

    available = max(38, table_top - y - 18)
    row_h = available / 5
    font_size = 6.2 if compact else 7.0
    c.setFont("Helvetica", font_size)
    for index, goal in enumerate(GOAL_ORDER):
        entry = values.get(goal, {"impact": 0.0, "probability": 0.0, "risk": 0.0})
        row_y = header_y - (index + 1) * row_h
        c.drawString(left, row_y, GOAL_SHORT_LABELS[goal])
        c.drawRightString(impact_x, row_y, _fmt_number(float(entry["impact"])))
        c.drawRightString(prob_x, row_y, _fmt_probability(float(entry["probability"]), digits=2))
        c.drawRightString(risk_x, row_y, _fmt_number(float(entry["risk"])))


def _draw_compact_card(
    c: canvas.Canvas,
    x: float,
    y: float,
    width: float,
    height: float,
    title: str,
    meta: str,
    values: dict[str, dict[str, float]],
) -> None:
    """Zeichnet eine kompakte Komponentenkarte in das RBD-PDF."""
    c.setStrokeGray(0.58)
    c.roundRect(x, y, width, height, 4, stroke=1, fill=0)
    c.setFont("Helvetica-Bold", 7.2)
    c.drawString(x + 5, y + height - 11, _fit_text(c, title, width - 10, 7.2))
    c.setFont("Helvetica", 5.8)
    c.setFillGray(0.4)
    c.drawString(x + 5, y + height - 20, _fit_text(c, meta, width - 10, 5.8))
    c.setFillGray(0)

    row_y = y + height - 31
    c.setFont("Helvetica", 5.7)
    for goal in GOAL_ORDER:
        entry = values[goal]
        text = (
            f"{GOAL_SHORT_LABELS[goal]}: I {_fmt_number(float(entry['impact']))} | "
            f"P {_fmt_probability(float(entry['probability']), digits=1)} | "
            f"R {_fmt_number(float(entry['risk']))}"
        )
        c.drawString(x + 5, row_y, _fit_text(c, text, width - 10, 5.7))
        row_y -= 9


def _draw_terminal(c: canvas.Canvas, cx: float, cy: float, label: str) -> None:
    """Zeichnet terminal in den PDF-Export."""
    c.setFillGray(0)
    c.circle(cx, cy, 7, stroke=0, fill=1)
    c.setFont("Helvetica", 6.5)
    c.drawCentredString(cx, cy - 18, label)


def _draw_continuation(
    c: canvas.Canvas,
    x: float,
    cy: float,
    width: float,
    *,
    direction: str,
) -> None:
    """Markiert einen Seitenumbruch innerhalb derselben RBD-Kette."""
    c.saveState()
    c.setStrokeGray(0.45)
    c.setFillGray(0.38)
    c.setFont("Helvetica-Oblique", 6.2)

    if direction == "in":
        # Die Kette kommt von der vorherigen PDF-Seite.
        c.line(x + 4, cy, x + width - 4, cy)
        c.line(x + width - 4, cy, x + width - 9, cy + 3)
        c.line(x + width - 4, cy, x + width - 9, cy - 3)
        c.drawCentredString(x + width / 2, cy - 16, "Fortsetzung")
    else:
        # Die Kette läuft auf der nächsten PDF-Seite weiter.
        c.line(x + 4, cy, x + width - 9, cy)
        c.line(x + width - 4, cy, x + width - 9, cy + 3)
        c.line(x + width - 4, cy, x + width - 9, cy - 3)
        c.drawCentredString(x + width / 2, cy - 16, "Fortsetzung")

    c.restoreState()


def _draw_arrow(c: canvas.Canvas, x1: float, y1: float, x2: float, y2: float) -> None:
    """Zeichnet arrow in den PDF-Export."""
    c.setStrokeGray(0.35)
    c.line(x1, y1, x2 - 5, y2)
    c.setFillGray(0.35)
    c.line(x2 - 5, y2, x2 - 10, y2 + 3)
    c.line(x2 - 5, y2, x2 - 10, y2 - 3)
    c.setFillGray(0)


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
        rows.append({"type": "direct", "id": str(usage["usage_id"]), "order": _safe_order(usage.get("sequence_order"))})
    for _, block in blocks.loc[blocks["process_id"].astype(str) == str(process_id)].iterrows():
        rows.append({"type": "block", "id": str(block["block_id"]), "order": _safe_order(block.get("sequence_order"))})
    rows.sort(key=lambda item: (item["order"], item["type"], item["id"]))
    return [(item["type"], item["id"]) for item in rows]


def _member_values(member: pd.Series, component: pd.Series) -> dict[str, dict[str, float]]:
    """Verarbeitet Werte eines Blockmitglieds."""
    values: dict[str, dict[str, float]] = {}
    for goal, (probability_column, impact_column) in GOALS.items():
        probability = float(component[probability_column])
        impact = float(member[impact_column])
        values[goal] = {"probability": probability, "impact": impact, "risk": impact * probability}
    return values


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


def _safe_order(value) -> int:
    """Bereitet Reihenfolge für eine sichere Verwendung vor."""
    try:
        if pd.isna(value):
            return 999999
        return int(value)
    except (TypeError, ValueError):
        return 999999


def _fit_text(c: canvas.Canvas, text: str, max_width: float, font_size: float) -> str:
    """Passt einen Text an den verfügbaren Platz im PDF an."""
    text = str(text).replace("·", "-")
    if stringWidth(text, c._fontname, font_size) <= max_width:
        return text
    suffix = "..."
    candidate = text
    while candidate and stringWidth(candidate + suffix, c._fontname, font_size) > max_width:
        candidate = candidate[:-1]
    return (candidate.rstrip() + suffix) if candidate else suffix


def _fmt_number(value: float) -> str:
    """Formatiert einen Zahlenwert für die Ausgabe."""
    formatted = f"{value:,.2f}"
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def _fmt_probability(value: float, *, digits: int = 3) -> str:
    """Formatiert eine Wahrscheinlichkeit für die Ausgabe."""
    return f"{value * 100:.{digits}f} %".replace(".", ",")
