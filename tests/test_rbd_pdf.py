"""Prüft die Erzeugung und Inhalte des RBD-PDFs.

Autor: Udo Schmidt
"""

from core.rbd_pdf import export_rbd_pdf


def test_rbd_pdf_export_returns_pdf(mini_model):
    """Prüft einen konkreten Anwendungsfall für den RBD-Export als PDF."""
    pdf = export_rbd_pdf(
        business_name="Mini-Beispiel IKT-Risikobewertung",
        processes=mini_model["processes"],
        components=mini_model["components"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )

    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 5000


def test_split_process_layer_has_single_start_and_end_across_parts(mini_model):
    """Prüft einen konkreten Anwendungsfall für den RBD-Export als PDF."""
    from io import BytesIO

    import pandas as pd
    from pypdf import PdfReader

    extra_processes = pd.DataFrame(
        [
            {
                "process_id": f"P{index}",
                "name": f"Zusatzprozess {index}",
                "description": "",
                "sort_order": index,
            }
            for index in range(3, 8)
        ]
    )
    processes = pd.concat(
        [mini_model["processes"], extra_processes],
        ignore_index=True,
    )

    pdf = export_rbd_pdf(
        business_name="Mehrteilige Prozesskette",
        processes=processes,
        components=mini_model["components"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )

    reader = PdfReader(BytesIO(pdf))
    process_layer_pages = [
        page.extract_text() or ""
        for page in reader.pages
        if "Prozessebene - Teil" in (page.extract_text() or "")
    ]

    assert len(process_layer_pages) == 4

    first = process_layer_pages[0]
    middle_pages = process_layer_pages[1:-1]
    last = process_layer_pages[-1]
    assert "Start" in first
    assert "Ende" not in first
    assert "Fortsetzung" in first

    for middle in middle_pages:
        assert "Start" not in middle
        assert "Ende" not in middle
        assert "Fortsetzung" in middle

    assert "Start" not in last
    assert "Ende" in last
    assert "Fortsetzung" in last
