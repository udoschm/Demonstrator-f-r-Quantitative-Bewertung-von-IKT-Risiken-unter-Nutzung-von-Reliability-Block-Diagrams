"""Setzt einheitliche Autor- und Dokumentmetadaten für Excel- und PDF-Exporte.

Autor: Udo Schmidt
"""

from __future__ import annotations


DOCUMENT_AUTHOR = "IKT-Risikobewertung mit Reliability Block Diagrams Demonstrator"


def apply_excel_document_metadata(workbook: object) -> None:
    """Setzt die sichtbaren Dokumenteigenschaften eines Excel-Exports einheitlich."""
    properties = getattr(workbook, "properties", None)
    if properties is None:
        return

    # In Excel entspricht ``creator`` dem Feld "Autor". ``lastModifiedBy``
    # wird ebenfalls gesetzt, damit beim Export kein Bibliotheks-/Systemname
    # als Bearbeiter erscheint.
    properties.creator = DOCUMENT_AUTHOR
    properties.lastModifiedBy = DOCUMENT_AUTHOR


def apply_reportlab_canvas_metadata(pdf_canvas: object, *, title: str | None = None) -> None:
    """Setzt Autor, Ersteller und Produzent eines ReportLab-PDFs einheitlich."""
    if title:
        pdf_canvas.setTitle(str(title))
    pdf_canvas.setAuthor(DOCUMENT_AUTHOR)
    pdf_canvas.setCreator(DOCUMENT_AUTHOR)
    pdf_canvas.setProducer(DOCUMENT_AUTHOR)
