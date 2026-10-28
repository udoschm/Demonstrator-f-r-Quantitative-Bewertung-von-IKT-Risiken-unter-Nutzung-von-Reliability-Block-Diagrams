"""Prüft die technische Detailebene in RBD- und Berechnungsdarstellung.

Autor: Udo Schmidt
"""

from io import BytesIO

import pandas as pd
from pypdf import PdfReader

from core.calculations_pdf import export_calculation_report_pdf
from core.engine import calculate_business_results, calculate_process_results
from core.rbd_pdf import export_rbd_pdf
from core.rbd_web import full_rbd_page_html
from core.technical import recalculate_component_probabilities


def _model_with_recursive_detail(mini_model):
    components = mini_model["components"].copy()
    extra = pd.DataFrame(
        [
            {"component_id":"K7","name":"App-Service","failure_rate":1/990,"repair_rate":1/10,"probability_a":0.01,"probability_c":0.04,"probability_i":0.03,"probability_au":0.02},
            {"component_id":"K8","name":"Datenbank","failure_rate":1/975,"repair_rate":1/25,"probability_a":0.025,"probability_c":0.05,"probability_i":0.035,"probability_au":0.025},
            {"component_id":"K9","name":"DB-Knoten A","failure_rate":1/960,"repair_rate":1/40,"probability_a":0.04,"probability_c":0.02,"probability_i":0.015,"probability_au":0.012},
            {"component_id":"K10","name":"DB-Knoten B","failure_rate":1/940,"repair_rate":1/60,"probability_a":0.06,"probability_c":0.025,"probability_i":0.02,"probability_au":0.014},
        ]
    )
    components = pd.concat([components, extra], ignore_index=True)
    decompositions = pd.DataFrame(
        [
            {"parent_component_id": "K1", "relation_type": "direct"},
            {"parent_component_id": "K8", "relation_type": "redundancy"},
        ]
    )
    members = pd.DataFrame(
        [
            {"parent_component_id":"K1","child_component_id":"K7","weight":pd.NA,"sort_order":1},
            {"parent_component_id":"K1","child_component_id":"K8","weight":pd.NA,"sort_order":2},
            {"parent_component_id":"K8","child_component_id":"K9","weight":pd.NA,"sort_order":1},
            {"parent_component_id":"K8","child_component_id":"K10","weight":pd.NA,"sort_order":2},
        ]
    )
    components = recalculate_component_probabilities(components, decompositions, members)
    return components, decompositions, members


def test_rbd_web_shows_recursive_technical_detail_level(mini_model):
    components, decompositions, members = _model_with_recursive_detail(mini_model)
    process_results = calculate_process_results(
        mini_model["processes"], components, mini_model["direct_usages"], mini_model["blocks"], mini_model["block_members"]
    )
    business_results = calculate_business_results(
        components, mini_model["direct_usages"], mini_model["blocks"], mini_model["block_members"]
    )

    html = full_rbd_page_html(
        business_name="Mini-Beispiel",
        processes=mini_model["processes"],
        process_results=process_results,
        business_results=business_results,
        components=components,
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
        technical_decompositions=decompositions,
        technical_members=members,
    )

    assert "Technische Detailebene" in html
    assert "K7 · App-Service" in html
    assert "K8 · Datenbank" in html
    assert "K9 · DB-Knoten A" in html
    assert "K10 · DB-Knoten B" in html
    assert "Direkte Abhängigkeit" in html
    assert "Redundanz" in html
    assert "Probability wird aus den Unterkomponenten berechnet" in html
    assert "<th>Schutzziel</th><th>Probability</th>" in html


def test_rbd_pdf_contains_technical_detail_pages(mini_model):
    components, decompositions, members = _model_with_recursive_detail(mini_model)
    pdf = export_rbd_pdf(
        business_name="Mini-Beispiel",
        processes=mini_model["processes"],
        components=components,
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
        technical_decompositions=decompositions,
        technical_members=members,
    )
    text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(pdf)).pages)

    assert "Technische Detailebene: K8" in text
    assert "Technische Detailebene: K1" in text
    assert "DB-Knoten A" in text
    assert "App-Service" in text


def test_calculation_pdf_contains_bottom_up_technical_decomposition(mini_model):
    components, decompositions, members = _model_with_recursive_detail(mini_model)
    pdf = export_calculation_report_pdf(
        business_name="Mini-Beispiel",
        components=components,
        processes=mini_model["processes"],
        direct_usages=mini_model["direct_usages"],
        blocks=mini_model["blocks"],
        block_members=mini_model["block_members"],
        technical_decompositions=decompositions,
        technical_members=members,
    )
    text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(pdf)).pages)

    assert "02 - Technische Detailebene" in text
    assert "K8 - Datenbank" in text
    assert "K1 - Jira" in text
    detail_text = text.split("02 - Technische Detailebene", 1)[1].split("03 - Technische Bausteine", 1)[0]
    assert detail_text.index("K8 - Datenbank") < detail_text.index("K1 - Jira")
    assert "Unterkomponente" in text
    assert "Probability" in text
