"""Prüft die bedarfsgesteuerte Erzeugung des Berechnungs-PDFs.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_calculation_pdf_is_created_only_after_explicit_button_click():
    """Prüft einen konkreten Anwendungsfall für die verzögerte Erzeugung des Berechnungs-PDFs."""
    source = (ROOT / "views" / "calculations.py").read_text(encoding="utf-8")

    button_pos = source.index('if st.button(')
    create_key_pos = source.index('key="create_calculation_report_pdf"')
    export_pos = source.index("export_calculation_report_pdf(", create_key_pos)

    assert button_pos < create_key_pos < export_pos
    assert '"PDF erstellen"' in source
    assert '"PDF herunterladen"' in source


def test_generated_pdf_is_kept_in_session_state_for_download():
    """Prüft einen konkreten Anwendungsfall für die verzögerte Erzeugung des Berechnungs-PDFs."""
    source = (ROOT / "views" / "calculations.py").read_text(encoding="utf-8")

    assert "st.session_state.calculation_report_pdf = calculation_pdf" in source
    assert (
        "st.session_state.calculation_report_pdf_signature ="
        in source
    )
    assert "data=st.session_state.calculation_report_pdf" in source


def test_stale_generated_pdf_is_invalidated_when_model_changes():
    """Prüft einen konkreten Anwendungsfall für die verzögerte Erzeugung des Berechnungs-PDFs."""
    source = (ROOT / "views" / "calculations.py").read_text(encoding="utf-8")

    assert "def _calculation_pdf_signature()" in source
    assert "model_signature(" in source
    assert 'st.session_state.pop("calculation_report_pdf", None)' in source
    assert (
        'st.session_state.pop("calculation_report_pdf_signature", None)'
        in source
    )


def test_pdf_creation_has_progress_feedback():
    """Prüft einen konkreten Anwendungsfall für die verzögerte Erzeugung des Berechnungs-PDFs."""
    source = (ROOT / "views" / "calculations.py").read_text(encoding="utf-8")

    assert 'with st.spinner("Berechnungen werden erstellt ..."):' in source
