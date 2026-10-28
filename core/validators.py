"""Enthält einfache Prüf- und Umwandlungsfunktionen für Benutzereingaben.

Autor: Udo Schmidt
"""

from __future__ import annotations

import pandas as pd


def require_text(value: str, field_name: str) -> str:
    """Prüft Textwerte und meldet ungültige Eingaben."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} darf nicht leer sein.")
    return cleaned


def require_unique_name(
    dataframe: pd.DataFrame,
    value: str,
    column: str,
    entity_name: str,
    *,
    exclude_column: str | None = None,
    exclude_value: str | None = None,
) -> None:
    """Prüft Namen case-insensitiv; ein aktuell bearbeiteter Datensatz kann ausgenommen werden."""
    if dataframe.empty:
        return

    candidates = dataframe.copy()
    if exclude_column is not None and exclude_value is not None and exclude_column in candidates.columns:
        candidates = candidates.loc[
            candidates[exclude_column].astype(str) != str(exclude_value)
        ]

    normalized_existing = candidates[column].astype(str).str.strip().str.casefold()
    if value.strip().casefold() in normalized_existing.values:
        raise ValueError(f"{entity_name} '{value}' existiert bereits.")


def probability_percent_to_decimal(value: float) -> float:
    """Wandelt einen Prozentwert der Wahrscheinlichkeit in einen Dezimalwert um."""
    if not 0 <= value <= 100:
        raise ValueError("Eine Wahrscheinlichkeit in Prozent muss zwischen 0 und 100 liegen.")
    return value / 100.0


def require_impacts(impacts: dict[str, float]) -> None:
    """Prüft die Impact-Werte und meldet ungültige Eingaben."""
    if any(float(value) < 0 for value in impacts.values()):
        raise ValueError("Impacts dürfen nicht negativ sein.")


def require_weight_sum(weights: list[float], tolerance: float = 1e-6) -> None:
    """Prüft die Summe der Gewichte und meldet ungültige Eingaben."""
    if abs(sum(weights) - 1.0) > tolerance:
        raise ValueError("Die Gewichte müssen zusammen genau 100 % ergeben.")
