"""Prüft Inhalte und Aufbau der interaktiven RBD-Darstellung.

Autor: Udo Schmidt
"""

from core.engine import calculate_business_results, calculate_process_results
from core.rbd_web import full_rbd_page_html


def test_full_rbd_is_visible_and_interactive(mini_model):
    """Prüft einen konkreten Anwendungsfall für die interaktive RBD-Darstellung."""
    process_results = calculate_process_results(
        mini_model["processes"],
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )
    business_results = calculate_business_results(
        mini_model["components"],
        mini_model["direct_usages"],
        mini_model["blocks"],
        mini_model["block_members"],
    )

    html = full_rbd_page_html(
        business_name="Mini-Beispiel",
        processes=mini_model["processes"],
        process_results=process_results,
        business_results=business_results,
        components=mini_model["components"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
    )

    assert "P1" in html
    assert "P2" in html
    assert "K1 · Jira" in html
    assert "Z1 · Meldequellen" in html
    assert "Berechneter Z-Block" in html
    assert "Businessobjektebene" in html
    assert "Prozessebene" in html
    assert "Technische Ebene" in html
    assert "<th>Schutzziel</th>" in html
    assert "<th>Probability</th>" in html
    assert ">Av</th>" in html
    assert ">Conf</th>" in html
    assert ">Int</th>" in html
    assert ">Au</th>" in html

    # Es gibt keine aufklappbaren RBD-Bestandteile mehr.
    assert "<details" not in html
    assert "<summary" not in html

    # Klickdetails werden direkt in der Seite vorbereitet.
    assert "data-rbd-detail" in html
    assert "showModal" in html
    assert "rbd-detail-dialog" in html

    # Direkte Nutzungen und Z-Blöcke können aus dem Detailfenster
    # direkt in die passende Modellierungsstelle springen.
    assert "rbd-detail-edit" in html
    assert '"view": "Modellierung"' in html
    assert '"element_type": "direct"' in html
    assert '"element_type": "block"' in html
    assert "window.history.replaceState" in html
    assert 'input[type="radio"]' in html
    assert "window.location.assign" not in html
