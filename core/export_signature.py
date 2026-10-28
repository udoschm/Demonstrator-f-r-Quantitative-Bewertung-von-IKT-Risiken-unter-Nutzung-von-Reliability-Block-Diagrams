"""Erzeugt eine Prüfsignatur der Modelldaten, damit zwischengespeicherte Exporte bei Änderungen neu erstellt werden.

Autor: Udo Schmidt
"""

from __future__ import annotations

import hashlib

import pandas as pd


def model_signature(business_name: str, *frames: pd.DataFrame) -> str:
    """Erzeugt eine einfache Prüfsignatur für die aktuellen Modelldaten."""
    digest = hashlib.sha256()
    digest.update(str(business_name or "").encode("utf-8"))

    for frame in frames:
        if not isinstance(frame, pd.DataFrame):
            digest.update(b"<missing>")
            continue
        digest.update("|".join(map(str, frame.columns)).encode("utf-8"))
        digest.update(str(frame.shape).encode("utf-8"))
        if frame.empty:
            continue
        hashed = pd.util.hash_pandas_object(frame, index=True, categorize=True)
        digest.update(hashed.values.tobytes())
    return digest.hexdigest()
