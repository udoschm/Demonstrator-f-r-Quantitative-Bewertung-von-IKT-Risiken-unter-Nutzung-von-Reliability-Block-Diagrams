"""Liest und schreibt die lokal gespeicherten Projektdateien im Datenverzeichnis.

Autor: Udo Schmidt
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any


AUTOSAVE_VERSION = 1


def write_autosave_payload(
    project_id: str,
    payload: dict[str, Any],
    *,
    data_dir: Path | None = None,
) -> None:
    """Speichert die Autosave-Daten eines Projekts sicher auf dem Datenträger."""
    target = autosave_path(project_id, data_dir=data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)

    serialized = json.dumps(
        payload,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    )

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=target.parent,
        prefix=f".{target.stem}_",
        suffix=".tmp",
        delete=False,
    ) as temporary:
        temporary.write(serialized)
        temporary.flush()
        os.fsync(temporary.fileno())
        temporary_path = Path(temporary.name)

    os.replace(temporary_path, target)


def read_autosave_payload(
    project_id: str,
    *,
    data_dir: Path | None = None,
) -> dict[str, Any] | None:
    """Liest die zuletzt gespeicherten Autosave-Daten eines Projekts ein."""
    target = autosave_path(project_id, data_dir=data_dir)
    if not target.exists():
        return None

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    if not isinstance(payload, dict):
        return None

    if payload.get("autosave_version") != AUTOSAVE_VERSION:
        return None

    return payload


def autosave_path(
    project_id: str,
    *,
    data_dir: Path | None = None,
) -> Path:
    """Ermittelt den Speicherpfad für die Autosave-Datei eines Projekts."""
    safe_id = safe_project_id(project_id)
    if not safe_id:
        raise ValueError("Ungültige Projekt-ID.")

    directory = data_dir or default_data_dir()
    return directory / f"{safe_id}.json"


def default_data_dir() -> Path:
    """Liefert den Standardwert für Daten dir."""
    configured = os.getenv("RBD_DATA_DIR")
    if configured:
        return Path(configured).expanduser().resolve()

    return Path(__file__).resolve().parents[1] / ".rbd_data"


def safe_project_id(value: object) -> str | None:
    """Bereitet Projekt ID für eine sichere Verwendung vor."""
    if value is None:
        return None

    candidate = str(value).strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", candidate):
        return None

    return candidate


def list_autosave_projects(
    *,
    data_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Liest die verfügbaren Autosave-Projekte für die Projektübersicht."""
    directory = data_dir or default_data_dir()
    if not directory.exists():
        return []

    projects: list[dict[str, Any]] = []

    for path in directory.glob("*.json"):
        if path.name.endswith(".invalid.json"):
            continue

        project_id = safe_project_id(path.stem)
        if not project_id:
            continue

        payload = read_autosave_payload(project_id, data_dir=directory)
        if payload is None:
            continue

        project = payload.get("project")
        if not isinstance(project, dict):
            continue

        tables = project.get("tables")
        if not isinstance(tables, dict):
            tables = {}

        business_name = str(project.get("business_name", "") or "").strip()

        try:
            modified_at = path.stat().st_mtime
        except OSError:
            modified_at = 0.0

        projects.append(
            {
                "project_id": project_id,
                "business_name": business_name or "Unbenanntes Projekt",
                "component_count": len(tables.get("components", []) or []),
                "process_count": len(tables.get("processes", []) or []),
                "block_count": len(tables.get("blocks", []) or []),
                "modified_at": modified_at,
            }
        )

    projects.sort(
        key=lambda item: float(item.get("modified_at", 0.0)),
        reverse=True,
    )
    return projects
