"""Prüft Speichern, Laden und Wiederherstellen von Projekten.

Autor: Udo Schmidt
"""

from core.persistence_store import (
    AUTOSAVE_VERSION,
    autosave_path,
    list_autosave_projects,
    read_autosave_payload,
    write_autosave_payload,
)


def test_autosave_roundtrip(tmp_path):
    """Prüft einen konkreten Anwendungsfall für das Speichern und Laden von Projekten."""
    payload = {
        "autosave_version": AUTOSAVE_VERSION,
        "project": {
            "format_version": 1,
            "business_name": "Testprojekt",
            "tables": {
                "components": [],
                "processes": [],
                "direct_usages": [],
                "blocks": [],
                "block_members": [],
            },
        },
        "ui": {"main_navigation": "RBD"},
    }

    write_autosave_payload(
        "testprojekt_123",
        payload,
        data_dir=tmp_path,
    )

    restored = read_autosave_payload(
        "testprojekt_123",
        data_dir=tmp_path,
    )

    assert restored == payload
    assert autosave_path(
        "testprojekt_123",
        data_dir=tmp_path,
    ).exists()


def test_invalid_project_id_is_rejected(tmp_path):
    """Prüft einen konkreten Anwendungsfall für das Speichern und Laden von Projekten."""
    try:
        autosave_path("../../unsafe", data_dir=tmp_path)
    except ValueError:
        pass
    else:
        raise AssertionError("Unsichere Projekt-ID wurde nicht abgelehnt.")



def test_list_autosave_projects(tmp_path):
    """Prüft einen konkreten Anwendungsfall für das Speichern und Laden von Projekten."""
    first = {
        "autosave_version": AUTOSAVE_VERSION,
        "project": {
            "format_version": 1,
            "business_name": "Projekt A",
            "tables": {
                "components": [{"component_id": "K1"}],
                "processes": [{"process_id": "P1"}],
                "direct_usages": [],
                "blocks": [],
                "block_members": [],
            },
        },
        "ui": {"main_navigation": "Übersicht"},
    }
    second = {
        "autosave_version": AUTOSAVE_VERSION,
        "project": {
            "format_version": 1,
            "business_name": "Projekt B",
            "tables": {
                "components": [],
                "processes": [],
                "direct_usages": [],
                "blocks": [{"block_id": "Z1"}],
                "block_members": [],
            },
        },
        "ui": {"main_navigation": "RBD"},
    }

    write_autosave_payload("projekt_a_123", first, data_dir=tmp_path)
    write_autosave_payload("projekt_b_456", second, data_dir=tmp_path)

    projects = list_autosave_projects(data_dir=tmp_path)

    assert len(projects) == 2
    by_name = {item["business_name"]: item for item in projects}
    assert by_name["Projekt A"]["component_count"] == 1
    assert by_name["Projekt A"]["process_count"] == 1
    assert by_name["Projekt B"]["block_count"] == 1
