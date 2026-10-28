"""Prüft die Kennzeichnung technisch gebundener Unterkomponenten in der Übersicht."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENTS = ROOT / "views" / "components.py"
STYLES = ROOT / "core" / "styles.py"


def test_component_overview_marks_subcomponents_with_parent():
    source = COMPONENTS.read_text(encoding="utf-8")

    assert "_technical_parent_usage(" in source
    assert "Unterkomponente" in source
    assert "Verwendet in" in source
    assert "Technisch gebunden: keine separate Zuordnung zu Prozessen" in source
    assert "Z-Blöcken oder einer weiteren übergeordneten Komponente" in source


def test_technical_parameter_table_exposes_component_usage():
    source = COMPONENTS.read_text(encoding="utf-8")

    assert 'display["Technische Nutzung"]' in source
    assert '"Unterkomponente von "' in source
    assert 'else "Eigenständig"' in source


def test_subcomponent_marker_has_dedicated_styles():
    styles = STYLES.read_text(encoding="utf-8")

    assert ".component-subcomponent-status" in styles
    assert ".component-subcomponent-badge" in styles
    assert ".component-subcomponent-parent" in styles
