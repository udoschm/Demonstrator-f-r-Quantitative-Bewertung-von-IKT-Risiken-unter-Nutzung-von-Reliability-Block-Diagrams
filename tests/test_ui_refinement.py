"""Prüft ausgewählte Anpassungen der Benutzeroberfläche.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_project_context_is_global():
    """Prüft einen konkreten Anwendungsfall für die überarbeitete Bedienlogik der Oberfläche."""
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    ui = (ROOT / "core" / "ui.py").read_text(encoding="utf-8")

    assert "project_context_bar(" in app
    assert "ui-project-context" in ui
    assert "Gespeichert" in ui


def test_project_management_uses_cards_and_dialogs():
    """Prüft einen konkreten Anwendungsfall für die überarbeitete Bedienlogik der Oberfläche."""
    projects = (ROOT / "views" / "projects.py").read_text(encoding="utf-8")

    assert "Projekte durchsuchen" in projects
    assert '@st.dialog("Projekt löschen?")' in projects
    assert "Löschen bestätigen" not in projects


def test_component_and_process_lists_have_direct_edit():
    """Prüft einen konkreten Anwendungsfall für die überarbeitete Bedienlogik der Oberfläche."""
    components = (ROOT / "views" / "components.py").read_text(encoding="utf-8")
    processes = (ROOT / "views" / "processes.py").read_text(encoding="utf-8")

    assert "Komponenten durchsuchen" in components
    assert "edit_component_from_list_" in components
    assert '@st.dialog("Komponente löschen?")' in components

    assert "Prozesse durchsuchen" in processes
    assert "edit_process_from_list_" in processes
    assert '@st.dialog("Prozessschritt löschen?")' in processes


def test_validation_has_direct_edit_actions():
    """Prüft einen konkreten Anwendungsfall für die überarbeitete Bedienlogik der Oberfläche."""
    validation = (ROOT / "views" / "validation.py").read_text(encoding="utf-8")

    assert "**Bearbeiten**" in validation
    assert "request_navigation(**target)" in validation
    assert "edit_finding_" in validation



def test_component_and_process_subnavigation_is_removed():
    """Prüft einen konkreten Anwendungsfall für die überarbeitete Bedienlogik der Oberfläche."""
    components = (ROOT / "views" / "components.py").read_text(encoding="utf-8")
    processes = (ROOT / "views" / "processes.py").read_text(encoding="utf-8")
    navigation = (ROOT / "core" / "navigation.py").read_text(encoding="utf-8")

    assert '"Komponentenansicht"' not in components
    assert '"Prozessansicht"' not in processes
    assert 'key="component_page_mode"' not in components
    assert 'key="process_page_mode"' not in processes

    assert 'page_mode="Neu anlegen"' in components
    assert 'page_mode="Neu anlegen"' in processes
    assert '"page_mode": page_mode' in navigation



def test_quick_add_does_not_mutate_widget_bound_state_after_render():
    """Prüft einen konkreten Anwendungsfall für die überarbeitete Bedienlogik der Oberfläche."""
    components = (ROOT / "views" / "components.py").read_text(encoding="utf-8")
    processes = (ROOT / "views" / "processes.py").read_text(encoding="utf-8")

    quick_component = components.split('key="quick_add_component"', 1)[1].split(
        "with search_col:", 1
    )[0]
    quick_process = processes.split('key="quick_add_process"', 1)[1].split(
        "with search_col:", 1
    )[0]

    assert 'st.session_state["component_page_mode"]' not in quick_component
    assert 'request_navigation(' in quick_component

    assert 'st.session_state["process_page_mode"]' not in quick_process
    assert 'request_navigation(' in quick_process
