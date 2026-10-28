"""Enthält die grundlegenden mathematischen Formeln für Wahrscheinlichkeiten, Impacts und Risiken.

Autor: Udo Schmidt
"""

from __future__ import annotations

from math import prod



def probability_of_unavailability(failure_rate: float, repair_rate: float) -> float:
    """Berechnet die stationäre Nichtverfügbarkeit P_Av = λ / (λ + μ)."""
    if failure_rate < 0:
        raise ValueError("Die Ausfallrate λ darf nicht negativ sein.")
    if repair_rate <= 0:
        raise ValueError("Die Wiederherstellungsrate μ muss größer als 0 sein.")

    return failure_rate / (failure_rate + repair_rate)


def risk(impact: float, probability: float) -> float:
    """Berechnet R = I · P."""
    if impact < 0:
        raise ValueError("Der Impact darf nicht negativ sein.")
    if not 0 <= probability <= 1:
        raise ValueError("Die Probability muss zwischen 0 und 1 liegen.")

    return impact * probability


def series_probability(probabilities: list[float]) -> float:
    """Probability einer Beeinträchtigung bei Reihenschaltung."""
    if not probabilities:
        return 0.0
    _validate_probabilities(probabilities)
    return 1.0 - prod(1.0 - p for p in probabilities)


def weighted_block(
    probabilities: list[float],
    impacts: list[float],
    weights: list[float],
) -> dict[str, float]:
    """
    Berechnet einen gewichteten Z-Block.

    P_Z = Σ(w_i · P_i)
    R_Z = Σ(w_i · I_i · P_i)
    I_Z = R_Z / P_Z
    """
    if not (len(probabilities) == len(impacts) == len(weights)):
        raise ValueError("Probability, Impact und Gewicht müssen gleich viele Werte enthalten.")
    if len(probabilities) < 2:
        raise ValueError("Ein gewichteter Block benötigt mindestens zwei Komponenten.")

    _validate_probabilities(probabilities)
    _validate_impacts(impacts)

    if any(weight < 0 for weight in weights):
        raise ValueError("Gewichte dürfen nicht negativ sein.")
    if abs(sum(weights) - 1.0) > 1e-6:
        raise ValueError("Die Gewichte eines gewichteten Blocks müssen zusammen 100 % ergeben.")

    probability = sum(w * p for w, p in zip(weights, probabilities))
    block_risk = sum(w * i * p for w, i, p in zip(weights, impacts, probabilities))
    impact = block_risk / probability if probability > 0 else float("nan")

    return {"probability": probability, "impact": impact, "risk": block_risk}


def redundancy_availability(
    probabilities: list[float],
    impacts: list[float],
) -> dict[str, float]:
    """
    Redundanz für Availability.

    Der Block ist erst beeinträchtigt, wenn alle Alternativen gleichzeitig ausfallen.
    Für den Block-Impact wird entsprechend der Methodik der höchste Einzelimpact genutzt.
    """
    if len(probabilities) < 2 or len(probabilities) != len(impacts):
        raise ValueError("Ein Redundanzblock benötigt mindestens zwei passende Komponentenwerte.")

    _validate_probabilities(probabilities)
    _validate_impacts(impacts)

    probability = prod(probabilities)
    impact = max(impacts, default=0.0)
    return {"probability": probability, "impact": impact, "risk": impact * probability}


def redundancy_cia_two_components(
    probabilities: list[float],
    impacts: list[float],
) -> dict[str, float]:
    """
    Redundanz für Conf/Int/Au nach der im Bewertungsmodell beschriebenen Zwei-Komponenten-Logik.

    Es wird angenommen, dass bereits die Beeinträchtigung einer einzelnen gleichzeitig betriebenen oder erreichbaren redundanten Komponente den Gesamtblock beeinträchtigen kann.
    """
    if len(probabilities) != 2 or len(impacts) != 2:
        raise ValueError(
            "Für Conf/Int/Au unterstützt der Demonstrator bei Redundanz aktuell genau zwei Komponenten."
        )

    _validate_probabilities(probabilities)
    _validate_impacts(impacts)

    p1, p2 = probabilities
    i1, i2 = impacts

    probability = 1.0 - (1.0 - p1) * (1.0 - p2)
    block_risk = (
        i1 * p1 * (1.0 - p2)
        + i2 * (1.0 - p1) * p2
        + max(i1, i2) * p1 * p2
    )
    impact = block_risk / probability if probability > 0 else float("nan")

    return {"probability": probability, "impact": impact, "risk": block_risk}


def process_result(entries: list[dict[str, float]]) -> dict[str, float]:
    """Fasst direkt wirksame Bausteine eines Prozessschritts zusammen."""
    if not entries:
        return {"probability": 0.0, "impact": float("nan"), "risk": 0.0}

    probabilities = [entry["probability"] for entry in entries]
    risks = [entry["risk"] for entry in entries]

    probability = series_probability(probabilities)
    total_risk = sum(risks)
    impact = total_risk / probability if probability > 0 else float("nan")

    return {"probability": probability, "impact": impact, "risk": total_risk}


def _validate_probabilities(probabilities: list[float]) -> None:
    """Prüft die Wahrscheinlichkeiten auf gültige und konsistente Werte."""
    if any(not 0 <= p <= 1 for p in probabilities):
        raise ValueError("Alle Probabilities müssen zwischen 0 und 1 liegen.")


def _validate_impacts(impacts: list[float]) -> None:
    """Prüft die Impact-Werte auf gültige und konsistente Werte."""
    if any(i < 0 for i in impacts):
        raise ValueError("Impacts dürfen nicht negativ sein.")
