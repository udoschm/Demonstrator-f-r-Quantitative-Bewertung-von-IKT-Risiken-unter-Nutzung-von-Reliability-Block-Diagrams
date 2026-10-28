"""Prüft den Modellierungsarbeitsbereich und seine Vorschau.

Autor: Udo Schmidt
"""

from pathlib import Path

from core.rbd_web import process_model_preview_html


ROOT = Path(__file__).resolve().parents[1]


def test_process_model_preview_contains_current_structure(mini_model):
    """Prüft einen konkreten Anwendungsfall für die Bedienung der Modellierungsansicht."""
    html = process_model_preview_html(
        process_id="P1",
        components=mini_model["components"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )

    assert "Start" in html
    assert "Ende" in html
    assert "K1 · Jira" in html
    assert "Z1 · Meldequellen" in html
    assert "K2 · Splunk" in html
    assert "Gewichtet" in html
    assert "rbd-model-preview-flow" in html


def test_modeling_page_uses_live_preview_and_single_element_editor():
    """Prüft einen konkreten Anwendungsfall für die Bedienung der Modellierungsansicht."""
    modeling = (ROOT / "views" / "modeling.py").read_text(encoding="utf-8")

    assert "Live-RBD-Vorschau" in modeling
    assert "process_model_preview_html(" in modeling
    assert 'options=["Struktur", "Baustein bearbeiten", "Baustein hinzufügen"]' not in modeling
    assert "Baustein auswählen" in modeling
    assert "Baustein auswählen" in modeling
    assert '@st.dialog("Direkte Nutzung entfernen?")' in modeling
    assert '@st.dialog("Z-Block entfernen?")' in modeling


def test_structure_cards_jump_to_exact_editor():
    """Prüft einen konkreten Anwendungsfall für die Bedienung der Modellierungsansicht."""
    modeling = (ROOT / "views" / "modeling.py").read_text(encoding="utf-8")
    navigation = (ROOT / "core" / "navigation.py").read_text(encoding="utf-8")

    assert "structure_edit_" in modeling
    assert 'modeling_mode="Baustein bearbeiten"' in modeling
    assert '"modeling_mode": modeling_mode' in navigation



def test_modeling_has_no_visible_workspace_subnavigation():
    """Prüft einen konkreten Anwendungsfall für die Bedienung der Modellierungsansicht."""
    modeling = (ROOT / "views" / "modeling.py").read_text(encoding="utf-8")

    assert 'st.markdown("#### Arbeitsbereich")' not in modeling
    assert 'key=mode_key' not in modeling
    assert '"← Zurück"' in modeling
    assert 'modeling_mode="Struktur"' in modeling


def test_modeling_create_actions_return_to_structure():
    """Prüft einen konkreten Anwendungsfall für die Bedienung der Modellierungsansicht."""
    modeling = (ROOT / "views" / "modeling.py").read_text(encoding="utf-8")

    assert modeling.count('modeling_mode="Struktur"') >= 5
