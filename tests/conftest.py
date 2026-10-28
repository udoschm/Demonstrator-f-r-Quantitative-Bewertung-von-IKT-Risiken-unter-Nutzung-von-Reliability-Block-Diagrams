"""Gemeinsame Pytest-Konfiguration und Testvorbereitung.

Autor: Udo Schmidt
"""

from __future__ import annotations

import pandas as pd
import pytest


@pytest.fixture
def mini_model() -> dict[str, pd.DataFrame]:
    """Stellt ein kleines vollständiges Modell als Fixture für die Tests bereit."""
    components = pd.DataFrame(
        [
            {"component_id":"K1","name":"Jira","failure_rate":1/980,"repair_rate":1/20,"probability_a":0.02,"probability_c":0.01,"probability_i":0.015,"probability_au":0.008},
            {"component_id":"K2","name":"Splunk","failure_rate":1/960,"repair_rate":1/40,"probability_a":0.04,"probability_c":0.03,"probability_i":0.025,"probability_au":0.02},
            {"component_id":"K3","name":"Zabbix","failure_rate":1/940,"repair_rate":1/60,"probability_a":0.06,"probability_c":0.02,"probability_i":0.03,"probability_au":0.015},
            {"component_id":"K4","name":"Rechner","failure_rate":1/970,"repair_rate":1/30,"probability_a":0.03,"probability_c":0.025,"probability_i":0.02,"probability_au":0.01},
            {"component_id":"K5","name":"Firewall A","failure_rate":1/950,"repair_rate":1/50,"probability_a":0.05,"probability_c":0.015,"probability_i":0.02,"probability_au":0.012},
            {"component_id":"K6","name":"Firewall B","failure_rate":1/920,"repair_rate":1/80,"probability_a":0.08,"probability_c":0.01,"probability_i":0.018,"probability_au":0.01},
        ]
    )
    processes = pd.DataFrame(
        [
            {"process_id":"P1","name":"Meldung erkennen und Ticket erstellen","description":"","sort_order":1},
            {"process_id":"P2","name":"Maßnahme über Firewall durchführen","description":"","sort_order":2},
        ]
    )
    direct_usages = pd.DataFrame(
        [
            {"usage_id":"U1","process_id":"P1","component_id":"K1","sequence_order":2,"impact_a":10000,"impact_c":20000,"impact_i":15000,"impact_au":12000},
            {"usage_id":"U2","process_id":"P2","component_id":"K1","sequence_order":1,"impact_a":4000,"impact_c":10000,"impact_i":8000,"impact_au":7000},
            {"usage_id":"U3","process_id":"P2","component_id":"K4","sequence_order":2,"impact_a":7000,"impact_c":12000,"impact_i":9000,"impact_au":8000},
        ]
    )
    blocks = pd.DataFrame(
        [
            {"block_id":"Z1","process_id":"P1","name":"Meldequellen","block_type":"weighted","sequence_order":1},
            {"block_id":"Z2","process_id":"P2","name":"Firewall-Funktion","block_type":"redundancy","sequence_order":3},
        ]
    )
    block_members = pd.DataFrame(
        [
            {"block_id":"Z1","process_id":"P1","component_id":"K2","weight":0.4,"impact_a":8000,"impact_c":18000,"impact_i":14000,"impact_au":10000},
            {"block_id":"Z1","process_id":"P1","component_id":"K3","weight":0.6,"impact_a":12000,"impact_c":16000,"impact_i":13000,"impact_au":9000},
            {"block_id":"Z2","process_id":"P2","component_id":"K5","weight":None,"impact_a":15000,"impact_c":25000,"impact_i":20000,"impact_au":18000},
            {"block_id":"Z2","process_id":"P2","component_id":"K6","weight":None,"impact_a":15000,"impact_c":25000,"impact_i":20000,"impact_au":18000},
        ]
    )
    return {
        "components": components,
        "processes": processes,
        "direct_usages": direct_usages,
        "blocks": blocks,
        "block_members": block_members,
    }
