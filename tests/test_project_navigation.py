"""Prüft die Projekt- und Hauptnavigation.

Autor: Udo Schmidt
"""

from core.config import NAVIGATION


def test_projects_has_own_main_navigation_entry():
    """Prüft einen konkreten Anwendungsfall für die Navigation zur Projektverwaltung."""
    assert NAVIGATION[0] == "Projekte"
    assert "Übersicht" in NAVIGATION
    assert "Berechnungen" in NAVIGATION
    assert NAVIGATION.index("Ergebnisse") < NAVIGATION.index("Berechnungen") < NAVIGATION.index("RBD")
    assert NAVIGATION.index("Projekte") != NAVIGATION.index("Übersicht")
