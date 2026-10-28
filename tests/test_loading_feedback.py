"""Prüft Ladehinweise für längere Aktionen.

Autor: Udo Schmidt
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _source(relative: str) -> str:
    """Liest den benötigten Quelltext für die nachfolgenden Prüfungen ein."""
    return (ROOT / relative).read_text(encoding="utf-8")


def test_results_show_loading_feedback_for_heavy_work():
    """Prüft einen konkreten Anwendungsfall für die Ladehinweise bei längeren Aktionen."""
    source = _source("views/results.py")

    assert 'with st.spinner("Ergebnisse werden berechnet ..."):' in source
    assert 'with st.spinner("Risikowert-Treemap wird aufgebaut ..."):' in source

    calculation_spinner = source.index(
        'with st.spinner("Ergebnisse werden berechnet ..."):'
    )
    business_calc = source.index("business = calculate_business_results(")
    process_calc = source.index("processes = calculate_process_results(")
    contribution_calc = source.index(
        "business_contributions = calculate_business_contributions("
    )

    assert calculation_spinner < business_calc
    assert calculation_spinner < process_calc
    assert calculation_spinner < contribution_calc


def test_validation_shows_loading_feedback():
    """Prüft einen konkreten Anwendungsfall für die Ladehinweise bei längeren Aktionen."""
    source = _source("views/validation.py")

    spinner = source.index('with st.spinner("Modell wird geprüft ..."):')
    validation = source.index("findings = validate_model(")

    assert spinner < validation


def test_json_import_shows_loading_feedback_only_on_import_action():
    """Prüft einen konkreten Anwendungsfall für die Ladehinweise bei längeren Aktionen."""
    source = _source("views/projects.py")

    button = source.index('key="import_project_json_button"')
    spinner = source.index(
        'with st.spinner("Projekt wird importiert und geprüft ..."):'
    )
    importer = source.index("project = import_project_json(")

    assert button < spinner < importer


def test_existing_pdf_loading_feedback_is_preserved():
    """Prüft einen konkreten Anwendungsfall für die Ladehinweise bei längeren Aktionen."""
    results = _source("views/results.py")
    rbd = _source("views/rbd.py")
    calculations = _source("views/calculations.py")

    assert 'st.spinner("Management Summary wird erstellt ...")' in results
    assert 'st.spinner("RBD-PDF wird erstellt ...")' in rbd
    assert 'st.spinner("Berechnungen werden erstellt ...")' in calculations
