"""Prüft kurze Benachrichtigungen nach Änderungen.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_global_toast_renderer_is_used():
    """Prüft einen konkreten Anwendungsfall für die Toast-Benachrichtigungen der Oberfläche."""
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "from core.notifications import render_toasts" in app
    assert "render_toasts()" in app


def test_project_success_messages_are_not_rendered_inline():
    """Prüft einen konkreten Anwendungsfall für die Toast-Benachrichtigungen der Oberfläche."""
    projects = (ROOT / "views" / "projects.py").read_text(encoding="utf-8")
    assert "def _render_notices" not in projects
    assert 'st.success("Projekt wurde gelöscht.")' not in projects


def test_crud_actions_use_toast_queue():
    """Prüft einen konkreten Anwendungsfall für die Toast-Benachrichtigungen der Oberfläche."""
    components = (ROOT / "views" / "components.py").read_text(encoding="utf-8")
    processes = (ROOT / "views" / "processes.py").read_text(encoding="utf-8")
    modeling = (ROOT / "views" / "modeling.py").read_text(encoding="utf-8")

    assert "queue_toast" in components
    assert "queue_toast" in processes
    assert "queue_toast" in modeling

    # Statusanzeigen dürfen inline bleiben; CRUD-Bestätigungen nicht.
    assert "Gewichtssumme: 100 %" in modeling
