"""Erzeugt kompakte HTML-Darstellungen für Prozesswerte und Prozessketten.

Autor: Udo Schmidt
"""

from __future__ import annotations

from html import escape

import pandas as pd


def process_risk_chain_html(
    processes: pd.DataFrame,
    goal: str,
    process_order: list[str] | None = None,
) -> str:
    """Horizontale Prozesskette mit den berechneten Werten eines Schutzziels."""
    rows = processes.loc[processes["goal"].astype(str) == str(goal)].copy()
    if rows.empty:
        return '<div class="process-risk-empty">Keine Prozesswerte vorhanden.</div>'

    available_ids = rows["process_id"].astype(str).drop_duplicates().tolist()
    if process_order:
        requested = [str(process_id) for process_id in process_order]
        ordered_ids = [
            process_id
            for process_id in requested
            if process_id in available_ids
        ]
        ordered_ids.extend(
            process_id
            for process_id in available_ids
            if process_id not in ordered_ids
        )
    else:
        ordered_ids = available_ids

    by_id = {
        str(row.process_id): row
        for row in rows.itertuples()
    }

    highest_id = max(
        ordered_ids,
        key=lambda process_id: float(by_id[process_id].risk),
    )

    parts: list[str] = [
        '<div class="process-risk-chain-scroll">',
        '<div class="process-risk-chain">',
    ]

    for index, process_id in enumerate(ordered_ids):
        row = by_id[process_id]
        risk = float(row.risk)
        probability = float(row.probability)
        impact = float(row.impact)

        badge = (
            '<span class="process-risk-badge">höchster Risikowert</span>'
            if process_id == highest_id
            else ""
        )

        card_class = (
            "process-risk-card is-highest"
            if process_id == highest_id
            else "process-risk-card"
        )
        parts.append(
            f'''
            <div class="{card_class}">
                <div class="process-risk-card-head">
                    <span class="process-risk-id">{escape(process_id)}</span>
                    {badge}
                </div>
                <div class="process-risk-name">{escape(str(row.process_name))}</div>
                <div class="process-risk-value">{_format_currency(risk)}</div>
                <div class="process-risk-meta">
                    P {_format_probability(probability)}
                    <span>·</span>
                    Impact {_format_currency(impact)}
                </div>
            </div>
            '''
        )

        if index < len(ordered_ids) - 1:
            parts.append('<div class="process-risk-arrow">→</div>')

    parts.extend(["</div>", "</div>"])
    return "".join(parts)


def _format_probability(value: float) -> str:
    """Formatiert eine Wahrscheinlichkeit für die Ausgabe."""
    return f"{value * 100:.2f} %".replace(".", ",")


def _format_currency(value: float) -> str:
    """Formatiert einen Geldbetrag für die Ausgabe."""
    return (
        f"{value:,.2f} €"
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )
