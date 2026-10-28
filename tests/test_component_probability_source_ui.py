"""Prüft die intuitive Auswahl der Probability-Quelle in der Komponentenansicht."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENTS = ROOT / "views" / "components.py"


def test_component_create_and_editor_offer_probability_source_selection():
    source = COMPONENTS.read_text(encoding="utf-8")

    assert source.count('options=["Direkte Eingabe", "Technische Zerlegung"]') >= 2
    assert 'key="create_component_probability_source"' in source
    assert 'if selected_source == "Direkte Eingabe":' in source
    assert '_technical_decomposition_editor(' in source
    assert '_technical_decomposition_inputs(' in source
    assert 'Beim Speichern wird die aktuelle technische Zerlegung entfernt.' in source


def test_technical_decomposition_shows_children_without_live_result_preview():
    source = COMPONENTS.read_text(encoding="utf-8")

    assert 'Ausgewählte Unterkomponenten' in source
    assert '_render_technical_child_cards(' in source
    assert 'Berechnetes Ergebnis' not in source
    assert '_technical_probability_preview(' not in source
    assert 'Berechnungsregel anzeigen' not in source


def test_requested_component_text_cleanup():
    source = COMPONENTS.read_text(encoding="utf-8")

    assert 'st.markdown("#### Weitere Schutzziele")' in source
    assert 'Weitere Schutzziele · jährliche Probability' not in source
    assert 'Prozessbezogene Impacts werden auf dieser Ebene nicht erfasst.' not in source
