"""Prüft, dass Fachseiten nur mit geöffnetem Projekt verfügbar sind.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_app_locks_navigation_without_open_project():
    """Prüft einen konkreten Anwendungsfall für das Verhalten ohne geöffnetes Projekt."""
    app = (ROOT / "app.py").read_text(encoding="utf-8")

    assert 'navigation_options = NAVIGATION if project_open else ["Projekte"]' in app
    assert "if not project_open:" in app
    assert "Kein Projekt geöffnet" in app


def test_persistence_does_not_auto_create_project_on_start():
    """Prüft einen konkreten Anwendungsfall für das Verhalten ohne geöffnetes Projekt."""
    persistence = (ROOT / "core" / "persistence.py").read_text(encoding="utf-8")

    initialize_block = persistence.split(
        "def initialize_persistence()", 1
    )[1].split("def autosave_current_session", 1)[0]

    assert "uuid.uuid4()" not in initialize_block
    assert "return None" in initialize_block
    assert "Ohne geöffnetes Projekt wird bewusst nichts angelegt" in persistence


def test_delete_current_project_returns_to_project_manager():
    """Prüft einen konkreten Anwendungsfall für das Verhalten ohne geöffnetes Projekt."""
    persistence = (ROOT / "core" / "persistence.py").read_text(encoding="utf-8")

    delete_block = persistence.split(
        "def delete_saved_project", 1
    )[1].split("def _resolve_project_id", 1)[0]

    assert 'st.session_state["main_navigation"] = "Projekte"' in delete_block
    assert "uuid.uuid4()" not in delete_block
