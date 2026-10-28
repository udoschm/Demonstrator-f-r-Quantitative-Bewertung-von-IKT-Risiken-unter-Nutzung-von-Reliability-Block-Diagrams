"""Enthält die zentralen CSS-Anpassungen für das Erscheinungsbild der Streamlit-Oberfläche.

Autor: Udo Schmidt
"""

import streamlit as st


def apply_global_styles() -> None:
    """Zentrale Styles für eine kompakte, ruhige und übersichtliche Web-App."""
    st.markdown(
        """
        <style>
            :root {
                --ui-border: rgba(128, 128, 128, 0.24);
                --ui-border-strong: rgba(128, 128, 128, 0.38);
                --ui-muted: rgba(128, 128, 128, 0.88);
                --ui-soft: rgba(128, 128, 128, 0.07);
            }

            .block-container {
                padding-top: 1.4rem;
                padding-bottom: 3rem;
                max-width: 1420px;
            }

            h1 {
                font-size: 1.55rem !important;
                margin-bottom: 0.65rem !important;
            }

            h2, h3 {
                letter-spacing: -0.015em;
            }

            /* Top navigation */
            div[data-testid="stRadio"] > div[role="radiogroup"] {
                gap: 0.25rem;
                flex-wrap: wrap;
            }

            div[data-testid="stRadio"] > div[role="radiogroup"] label {
                border: 1px solid var(--ui-border);
                border-radius: 8px;
                padding: 0.35rem 0.7rem;
                margin: 0 !important;
            }

            /* Page / section hierarchy */
            .ui-page-header {
                margin: 0.2rem 0 1.25rem 0;
                max-width: 900px;
            }

            .ui-eyebrow {
                font-size: 0.72rem;
                font-weight: 650;
                text-transform: uppercase;
                letter-spacing: 0.08em;
                opacity: 0.58;
                margin-bottom: 0.35rem;
            }

            .ui-page-title {
                font-size: 1.6rem;
                font-weight: 700;
                line-height: 1.15;
                letter-spacing: -0.025em;
            }

            .ui-page-description {
                margin-top: 0.42rem;
                line-height: 1.5;
                opacity: 0.68;
                max-width: 780px;
            }

            .ui-section-intro {
                margin: 0.25rem 0 0.8rem 0;
            }

            .ui-section-title {
                font-size: 1.05rem;
                font-weight: 650;
            }

            .ui-section-description {
                margin-top: 0.18rem;
                font-size: 0.88rem;
                opacity: 0.66;
                line-height: 1.45;
            }

            /* Komponentenübersicht: technisch gebundene Unterkomponenten */
            .component-subcomponent-status {
                display: flex;
                align-items: center;
                flex-wrap: wrap;
                gap: 0.42rem;
                margin: 0.22rem 0 0.12rem 0;
            }

            .component-subcomponent-badge {
                display: inline-flex;
                align-items: center;
                border: 1px solid rgba(255, 166, 0, 0.55);
                background: rgba(255, 166, 0, 0.10);
                border-radius: 999px;
                padding: 0.12rem 0.48rem;
                font-size: 0.7rem;
                font-weight: 700;
                line-height: 1.25;
                white-space: nowrap;
            }

            .component-subcomponent-parent {
                font-size: 0.78rem;
                font-weight: 600;
                opacity: 0.78;
            }

            .ui-workflow-bar {
                display: grid;
                grid-template-columns: repeat(4, minmax(120px, 1fr));
                gap: 0.6rem;
                margin: 0.3rem 0 1.1rem 0;
            }

            .ui-status {
                border: 1px solid var(--ui-border);
                border-radius: 9px;
                padding: 0.62rem 0.75rem;
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 0.7rem;
                min-width: 0;
            }

            .ui-status span {
                font-size: 0.76rem;
                opacity: 0.62;
            }

            .ui-status strong {
                font-size: 0.86rem;
                font-weight: 650;
                white-space: nowrap;
            }


            /* Globaler Projektkontext */
            .ui-project-context {
                border: 1px solid var(--ui-border);
                border-radius: 10px;
                padding: 0.62rem 0.8rem;
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 1rem;
                min-height: 46px;
            }

            .ui-project-context-main {
                display: flex;
                align-items: baseline;
                gap: 0.55rem;
                min-width: 0;
            }

            .ui-project-context-label {
                font-size: 0.68rem;
                text-transform: uppercase;
                letter-spacing: 0.06em;
                opacity: 0.5;
            }

            .ui-project-context-main strong {
                font-size: 0.88rem;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
            }

            .ui-project-context-meta {
                display: flex;
                gap: 0.8rem;
                flex-wrap: wrap;
                justify-content: flex-end;
                font-size: 0.72rem;
                opacity: 0.66;
            }

            /* Dialoge etwas ruhiger */
            div[data-testid="stDialog"] div[role="dialog"] {
                border-radius: 12px;
            }

            .rbd-tech-detail-list {
                display: grid;
                gap: 1rem;
            }

            .rbd-tech-tree-node {
                min-width: 0;
            }

            .rbd-tech-tree-node > .rbd-tech-probability-card {
                margin: 0 auto;
            }

            .rbd-tech-tree-relation {
                position: relative;
                margin: 0.65rem auto 0.55rem auto;
                width: max-content;
                max-width: min(360px, 92%);
                text-align: center;
                padding: 0.34rem 0.58rem;
                border: 1px dashed var(--ui-border-strong);
                border-radius: 7px;
                font-size: 0.72rem;
            }

            .rbd-tech-tree-relation span,
            .rbd-tech-tree-relation small {
                display: block;
            }

            .rbd-tech-tree-relation span {
                font-weight: 650;
            }

            .rbd-tech-tree-relation small {
                margin-top: 0.12rem;
                opacity: 0.56;
                font-size: 0.64rem;
            }

            .rbd-tech-tree-children {
                position: relative;
                display: flex;
                align-items: flex-start;
                justify-content: center;
                gap: 0.8rem;
                overflow-x: auto;
                padding: 0.7rem 0.2rem 0.2rem 0.2rem;
            }

            .rbd-tech-tree-children::before {
                content: "";
                position: absolute;
                top: 0;
                left: 8%;
                right: 8%;
                height: 1px;
                background: currentColor;
                opacity: 0.24;
            }

            .rbd-tech-tree-children > .rbd-tech-tree-node {
                position: relative;
                flex: 0 0 auto;
                padding-top: 0.55rem;
            }

            .rbd-tech-tree-children > .rbd-tech-tree-node::before {
                content: "";
                position: absolute;
                top: 0;
                left: 50%;
                width: 1px;
                height: 0.55rem;
                background: currentColor;
                opacity: 0.32;
            }

            .rbd-tech-probability-card {
                width: 240px;
                flex-basis: 240px;
            }

            .rbd-tech-probability-card table {
                font-size: 0.72rem;
            }

            @media (max-width: 900px) {
                .ui-project-context {
                    align-items: flex-start;
                    flex-direction: column;
                }

                .ui-project-context-meta {
                    justify-content: flex-start;
                }
            }

            /* Native Streamlit containers */
            div[data-testid="stVerticalBlockBorderWrapper"] {
                border-color: var(--ui-border) !important;
                border-radius: 10px !important;
            }

            div[data-testid="stMetric"] {
                border: 1px solid var(--ui-border);
                border-radius: 9px;
                padding: 0.72rem 0.85rem;
                min-height: 92px;
            }

            div[data-testid="stMetricLabel"] {
                opacity: 0.68;
            }

            div[data-testid="stDataFrame"] {
                border: 1px solid var(--ui-border);
                border-radius: 8px;
                overflow: hidden;
            }

            div[data-testid="stExpander"] {
                border-color: var(--ui-border) !important;
                border-radius: 9px !important;
            }

            div[data-testid="stTabs"] button[role="tab"] {
                font-size: 0.9rem;
            }

            .stButton button,
            .stDownloadButton button {
                border-radius: 8px;
            }

            /* Compact process/model sequence */
            .model-sequence-row {
                border: 1px solid var(--ui-border);
                border-radius: 8px;
                padding: 0.45rem 0.65rem;
                margin-bottom: 0.35rem;
            }


            /* Modellierung – kompakte Live-RBD-Vorschau */
            .rbd-model-preview-scroll {
                width: 100%;
                overflow-x: auto;
                padding: 0.25rem 0 0.45rem 0;
            }

            .rbd-model-preview-flow {
                display: flex;
                width: max-content;
                min-width: 100%;
                align-items: center;
                gap: 0;
                padding: 0.35rem 0.15rem;
            }

            .rbd-preview-node,
            .rbd-preview-empty {
                width: 190px;
                flex: 0 0 190px;
                min-height: 78px;
                border: 1px solid var(--ui-border-strong);
                border-radius: 9px;
                padding: 0.65rem 0.75rem;
                display: flex;
                flex-direction: column;
                justify-content: center;
                gap: 0.22rem;
            }

            .rbd-preview-node strong,
            .rbd-preview-block strong,
            .rbd-preview-empty strong {
                font-size: 0.82rem;
                line-height: 1.25;
            }

            .rbd-preview-type {
                font-size: 0.62rem;
                text-transform: uppercase;
                letter-spacing: 0.055em;
                opacity: 0.52;
            }

            .rbd-preview-empty {
                border-style: dashed;
                opacity: 0.65;
            }

            .rbd-preview-empty span {
                font-size: 0.68rem;
                line-height: 1.35;
            }

            .rbd-preview-block {
                width: 240px;
                flex: 0 0 240px;
                border: 1px solid var(--ui-border-strong);
                border-radius: 9px;
                overflow: hidden;
            }

            .rbd-preview-block-head {
                padding: 0.55rem 0.7rem;
                border-bottom: 1px solid var(--ui-border);
            }

            .rbd-preview-members {
                display: flex;
                flex-direction: column;
                gap: 0.25rem;
                padding: 0.48rem 0.7rem;
            }

            .rbd-preview-members span {
                border: 1px solid var(--ui-border);
                border-radius: 6px;
                padding: 0.25rem 0.4rem;
                font-size: 0.66rem;
                line-height: 1.25;
            }

            .rbd-preview-result {
                padding: 0.38rem 0.7rem;
                border-top: 1px solid var(--ui-border);
                font-size: 0.64rem;
                font-weight: 600;
                opacity: 0.72;
            }


            /* RBD – monochrom and part of webpage */
            .rbd-native-scroll {
                width: 100%;
                overflow-x: auto;
                padding: 0.25rem 0 0.75rem 0;
            }

            .rbd-native {
                color: inherit;
                font-family: inherit;
            }

            .rbd-native-flow {
                display: flex;
                width: max-content;
                min-width: 100%;
                align-items: center;
                gap: 0;
                padding: 0.3rem 0.1rem;
            }

            .rbd-native-single {
                display: flex;
                align-items: flex-start;
                padding: 0.15rem 0 0.65rem 0;
            }

            .rbd-card {
                width: 285px;
                flex: 0 0 285px;
                border: 1px solid var(--ui-border-strong);
                border-radius: 8px;
                overflow: hidden;
                background: transparent;
            }

            .rbd-card-compact {
                width: 260px;
                flex-basis: 260px;
            }

            .rbd-card-title {
                padding: 0.6rem 0.7rem 0.5rem 0.7rem;
                font-weight: 650;
                border-bottom: 1px solid var(--ui-border);
                line-height: 1.25;
            }

            .rbd-card-meta {
                margin-top: 0.22rem;
                font-size: 0.7rem;
                font-weight: 400;
                opacity: 0.58;
            }

            .rbd-card table {
                width: 100%;
                border-collapse: collapse;
                font-size: 0.74rem;
            }

            .rbd-card th,
            .rbd-card td {
                padding: 0.3rem 0.46rem;
                text-align: right;
                border-bottom: 1px solid rgba(128, 128, 128, 0.14);
                white-space: nowrap;
            }

            .rbd-card th:first-child,
            .rbd-card td:first-child {
                text-align: left;
            }

            .rbd-card thead th {
                font-size: 0.65rem;
                font-weight: 600;
                opacity: 0.55;
            }

            .rbd-card tbody tr:last-child th,
            .rbd-card tbody tr:last-child td {
                border-bottom: none;
            }

            .rbd-terminal-wrap {
                width: 48px;
                flex: 0 0 48px;
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                gap: 0.25rem;
                font-size: 0.62rem;
                opacity: 0.68;
            }

            .rbd-terminal {
                width: 18px;
                height: 18px;
                border-radius: 50%;
                background: currentColor;
            }

            .rbd-connector {
                width: 46px;
                flex: 0 0 46px;
                display: flex;
                align-items: center;
            }

            .rbd-connector-line {
                width: 37px;
                height: 1px;
                background: currentColor;
                opacity: 0.48;
            }

            .rbd-connector-arrow {
                width: 9px;
                margin-left: -2px;
                font-size: 1.25rem;
                line-height: 1rem;
                opacity: 0.62;
            }

            .rbd-block {
                flex: 0 0 auto;
                max-width: 820px;
                border: 1px dashed var(--ui-border-strong);
                border-radius: 8px;
                padding: 0.7rem;
            }

            .rbd-block-head {
                padding-bottom: 0.55rem;
            }

            .rbd-block-head strong {
                display: block;
                font-size: 0.86rem;
            }

            .rbd-block-head span {
                display: block;
                margin-top: 0.12rem;
                font-size: 0.7rem;
                opacity: 0.58;
            }

            .rbd-block-members {
                display: grid;
                grid-template-columns: repeat(2, minmax(260px, 1fr));
                gap: 0.55rem;
            }

            .rbd-block-result-static {
                margin-top: 0.65rem;
                border-top: 1px solid var(--ui-border);
                padding-top: 0.55rem;
                display: flex;
                align-items: flex-start;
                gap: 0.6rem;
            }

            .rbd-block-result-label {
                width: 108px;
                flex: 0 0 108px;
                padding-top: 0.55rem;
                font-size: 0.7rem;
                line-height: 1.35;
                opacity: 0.58;
            }

            .rbd-click-target {
                cursor: pointer;
                transition:
                    border-color 120ms ease,
                    background-color 120ms ease;
            }

            .rbd-click-target:hover,
            .rbd-click-target:focus-visible {
                border-color: currentColor;
                background: var(--ui-soft);
                outline: none;
            }

            .rbd-card.rbd-click-target {
                position: relative;
            }

            .rbd-card.rbd-click-target::after {
                content: "Details";
                position: absolute;
                top: 0.48rem;
                right: 0.55rem;
                font-size: 0.58rem;
                font-weight: 500;
                opacity: 0;
                transition: opacity 120ms ease;
            }

            .rbd-card.rbd-click-target:hover::after,
            .rbd-card.rbd-click-target:focus-visible::after {
                opacity: 0.5;
            }

            .rbd-page-native {
                margin-top: 1rem;
            }

            .rbd-click-hint {
                padding: 0.7rem 0.8rem;
                border: 1px solid var(--ui-border);
                border-radius: 8px;
                font-size: 0.82rem;
                opacity: 0.72;
                margin-bottom: 1.2rem;
            }

            .rbd-page-section {
                margin: 0 0 1.55rem 0;
            }

            .rbd-page-section-head {
                display: flex;
                align-items: flex-start;
                gap: 0.65rem;
                margin-bottom: 0.7rem;
            }

            .rbd-page-section-head > span {
                min-width: 28px;
                font-size: 0.68rem;
                font-weight: 650;
                opacity: 0.48;
                padding-top: 0.15rem;
            }

            .rbd-page-section-head strong {
                display: block;
                font-size: 1rem;
                font-weight: 650;
            }

            .rbd-page-section-head small {
                display: block;
                margin-top: 0.1rem;
                font-size: 0.76rem;
                opacity: 0.58;
            }

            .rbd-page-process {
                border-top: 1px solid var(--ui-border);
                padding: 0.85rem 0 0.75rem 0;
            }

            .rbd-page-process:first-child {
                border-top: none;
            }

            .rbd-page-process-head {
                margin-bottom: 0.45rem;
            }

            .rbd-page-process-head span {
                display: block;
                font-size: 0.68rem;
                opacity: 0.55;
            }

            .rbd-page-process-head strong {
                display: block;
                margin-top: 0.05rem;
                font-size: 0.9rem;
                font-weight: 600;
            }

            .rbd-detail-dialog {
                width: min(840px, calc(100vw - 2rem));
                max-height: min(82vh, 760px);
                border: 1px solid rgba(128, 128, 128, 0.48);
                border-radius: 10px;
                padding: 0;
                color: CanvasText;

                /*
                 * Wirklich deckender Dialog:
                 * light-dark() folgt dem Browser-/Streamlit-Farbschema,
                 * die Fallback-Farbe greift in älteren Browsern.
                 */
                background-color: #ffffff;
                background-color: light-dark(#ffffff, #0e1117);
                color-scheme: light dark;

                box-shadow: 0 18px 55px rgba(0, 0, 0, 0.38);
                isolation: isolate;
            }

            .rbd-detail-dialog::backdrop {
                background-color: rgba(0, 0, 0, 0.48);
                backdrop-filter: blur(2px);
            }

            .rbd-detail-dialog-inner {
                padding: 1rem;
                background-color: inherit;
                border-radius: inherit;
            }

            .rbd-detail-dialog-head {
                display: flex;
                align-items: flex-start;
                justify-content: space-between;
                gap: 1rem;
                padding-bottom: 0.8rem;
                border-bottom: 1px solid var(--ui-border);
            }

            .rbd-detail-dialog-head h3 {
                margin: 0.1rem 0 0 0;
                font-size: 1.05rem;
            }

            .rbd-detail-dialog-head p {
                margin: 0.25rem 0 0 0;
                font-size: 0.8rem;
                opacity: 0.65;
            }

            .rbd-detail-kicker {
                font-size: 0.66rem;
                font-weight: 650;
                text-transform: uppercase;
                letter-spacing: 0.06em;
                opacity: 0.48;
            }

            .rbd-detail-actions {
                display: flex;
                align-items: center;
                gap: 0.45rem;
            }

            .rbd-detail-edit {
                min-height: 34px;
                border: 1px solid currentColor;
                border-radius: 7px;
                background: transparent;
                color: inherit;
                cursor: pointer;
                padding: 0.42rem 0.75rem;
                font-size: 0.76rem;
                font-weight: 600;
            }

            .rbd-detail-edit:hover,
            .rbd-detail-edit:focus-visible {
                background: rgba(128, 128, 128, 0.10);
            }

            .rbd-detail-close {
                width: 34px;
                height: 34px;
                border: 1px solid var(--ui-border);
                border-radius: 7px;
                background: transparent;
                color: inherit;
                cursor: pointer;
                font-size: 1.25rem;
                line-height: 1;
            }

            .rbd-detail-meta {
                display: grid;
                grid-template-columns: repeat(3, minmax(0, 1fr));
                gap: 0.55rem;
                margin: 0.8rem 0;
            }

            .rbd-detail-meta-item {
                border: 1px solid var(--ui-border);
                border-radius: 7px;
                padding: 0.55rem 0.65rem;
                min-width: 0;
            }

            .rbd-detail-meta-item span,
            .rbd-detail-meta-item strong {
                display: block;
            }

            .rbd-detail-meta-item span {
                font-size: 0.65rem;
                opacity: 0.56;
            }

            .rbd-detail-meta-item strong {
                margin-top: 0.18rem;
                font-size: 0.78rem;
                font-weight: 600;
                overflow-wrap: anywhere;
            }

            .rbd-detail-table-wrap {
                overflow-x: auto;
            }

            .rbd-detail-table {
                width: 100%;
                border-collapse: collapse;
                font-size: 0.78rem;
            }

            .rbd-detail-table th,
            .rbd-detail-table td {
                padding: 0.48rem 0.55rem;
                text-align: right;
                border-bottom: 1px solid var(--ui-border);
                white-space: nowrap;
            }

            .rbd-detail-table th:first-child,
            .rbd-detail-table td:first-child {
                text-align: left;
            }

            .rbd-detail-table thead th {
                font-size: 0.68rem;
                opacity: 0.56;
            }

            .rbd-detail-table tbody tr:last-child th,
            .rbd-detail-table tbody tr:last-child td {
                border-bottom: none;
            }

            @media (max-width: 900px) {
                .ui-workflow-bar {
                    grid-template-columns: repeat(2, minmax(120px, 1fr));
                }

                .rbd-block-members {
                    grid-template-columns: 1fr;
                }

                .rbd-block-result-static {
                    display: block;
                }

                .rbd-block-result-label {
                    width: auto;
                    padding: 0 0 0.45rem 0;
                }

                .rbd-detail-meta {
                    grid-template-columns: repeat(2, minmax(0, 1fr));
                }
            }

/* Process result visualizations */
.process-risk-chain-scroll {
    overflow-x: auto;
    padding: 0.2rem 0 0.55rem 0;
    scrollbar-width: thin;
}

.process-risk-chain {
    display: flex;
    align-items: stretch;
    gap: 0.55rem;
    min-width: max-content;
}

.process-risk-card {
    width: 220px;
    min-height: 150px;
    border: 1px solid var(--ui-border);
    border-radius: 10px;
    padding: 0.85rem;
    background: var(--ui-soft);
    display: flex;
    flex-direction: column;
}

.process-risk-card.is-highest {
    border-color: var(--ui-border-strong);
    box-shadow: inset 0 0 0 1px var(--ui-border-strong);
}

.process-risk-card-head {
    min-height: 1.25rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
}

.process-risk-id {
    font-size: 0.75rem;
    font-weight: 700;
    opacity: 0.72;
}

.process-risk-badge {
    font-size: 0.66rem;
    padding: 0.1rem 0.38rem;
    border: 1px solid var(--ui-border-strong);
    border-radius: 999px;
    opacity: 0.78;
    white-space: nowrap;
}

.process-risk-name {
    margin-top: 0.5rem;
    font-size: 0.88rem;
    line-height: 1.3;
    max-width: 100%;
}

.process-risk-value {
    margin-top: auto;
    padding-top: 0.9rem;
    font-size: 1.1rem;
    font-weight: 700;
}

.process-risk-meta {
    margin-top: 0.22rem;
    display: flex;
    gap: 0.35rem;
    font-size: 0.72rem;
    opacity: 0.65;
    white-space: nowrap;
}

.process-risk-arrow {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    font-size: 1.15rem;
    opacity: 0.42;
}

.process-risk-empty {
    border: 1px dashed var(--ui-border);
    border-radius: 10px;
    padding: 1rem;
    opacity: 0.65;
}

/* Bottom-up calculation flow */
.calc-flow {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    overflow-x: auto;
    padding: 0.25rem 0 0.65rem 0;
    scrollbar-width: thin;
}

.calc-flow-step {
    min-width: 150px;
    border: 1px solid var(--ui-border);
    border-radius: 10px;
    padding: 0.7rem 0.8rem;
    background: var(--ui-soft);
    font-size: 0.82rem;
    font-weight: 600;
    white-space: nowrap;
}

.calc-flow-step span {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.55rem;
    height: 1.55rem;
    margin-right: 0.45rem;
    border: 1px solid var(--ui-border-strong);
    border-radius: 999px;
    font-size: 0.72rem;
    opacity: 0.8;
}

.calc-flow-arrow {
    flex: 0 0 auto;
    opacity: 0.45;
    font-size: 1rem;
}

/* Compact bottom-up calculations */
.calc-jump-nav {
    display: flex;
    gap: 0.45rem;
    flex-wrap: wrap;
    margin: 0.2rem 0 0.7rem 0;
}

.calc-jump-nav a {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    min-height: 38px;
    padding: 0.4rem 0.65rem;
    border: 1px solid var(--ui-border);
    border-radius: 999px;
    color: inherit;
    text-decoration: none;
    background: var(--ui-soft);
    font-size: 0.78rem;
    font-weight: 600;
}

.calc-jump-nav a span {
    opacity: 0.62;
    font-size: 0.7rem;
}

.calc-section-anchor {
    scroll-margin-top: 7rem;
    height: 1px;
}

.calc-process-heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 1rem;
    margin: 1.25rem 0 0.65rem 0;
    padding: 0.75rem 0.85rem;
    border-left: 3px solid var(--ui-border-strong);
    background: var(--ui-soft);
    border-radius: 0 8px 8px 0;
    font-size: 0.92rem;
}

.calc-process-heading > div:first-child {
    display: flex;
    gap: 0.55rem;
    align-items: baseline;
    min-width: 0;
}

.calc-process-heading > span:last-child {
    opacity: 0.6;
    font-size: 0.75rem;
    white-space: nowrap;
}

.calc-process-id {
    font-size: 0.72rem;
    font-weight: 700;
    opacity: 0.62;
}

.calc-result-banner {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 1rem;
    padding: 0.85rem 1rem;
    margin: 0.2rem 0 0.7rem 0;
    border: 1px solid var(--ui-border-strong);
    border-radius: 10px;
    background: var(--ui-soft);
}

.calc-result-banner > div:first-child {
    display: flex;
    flex-direction: column;
    gap: 0.08rem;
}

.calc-result-banner span {
    font-size: 0.7rem;
    opacity: 0.6;
}

.calc-result-banner strong {
    font-size: 1.05rem;
}

.calc-result-banner > div:last-child {
    font-size: 0.75rem;
    opacity: 0.62;
    text-align: right;
}

@media (max-width: 700px) {
    .calc-process-heading,
    .calc-result-banner {
        align-items: flex-start;
        flex-direction: column;
    }

    .calc-result-banner > div:last-child {
        text-align: left;
    }
}

.calc-toggle-hint {
    font-size: 0.75rem;
    opacity: 0.65;
}

.calc-step-title {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    margin: 0.55rem 0 0.25rem 0;
    padding: 0.3rem 0;
    border-bottom: 1px solid var(--ui-border);
}

.calc-step-title span {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 1.45rem;
    height: 1.45rem;
    padding: 0 0.25rem;
    border-radius: 999px;
    border: 1px solid var(--ui-border-strong);
    font-size: 0.68rem;
    font-weight: 700;
    opacity: 0.72;
}

.calc-step-title strong {
    font-size: 0.82rem;
}

/* Berechnungen – reduzierte Seitenstruktur */
.calc-simple-section {
    margin: 1.25rem 0 0.55rem 0;
    padding: 0 0 0.4rem 0;
    border-bottom: 1px solid var(--ui-border-strong);
}

.calc-simple-section strong {
    font-size: 0.9rem;
}

.calc-simple-section-description {
    margin-top: 0.18rem;
    font-size: 0.68rem;
    line-height: 1.4;
    opacity: 0.58;
}

.calc-simple-entity {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.75rem;
    margin: 0.85rem 0 0.35rem 0;
}

.calc-simple-entity strong {
    font-size: 0.8rem;
}

.calc-simple-entity-meta {
    font-size: 0.62rem;
    opacity: 0.5;
    white-space: nowrap;
}

.calc-simple-goal {
    margin: 0.75rem 0 0.3rem 0;
    padding-bottom: 0.25rem;
    border-bottom: 1px solid var(--ui-border);
    font-size: 0.72rem;
    font-weight: 750;
    text-transform: uppercase;
    letter-spacing: 0.035em;
}

.calc-step-label {
    margin: 0.58rem 0 0.18rem 0;
    font-size: 0.56rem;
    font-weight: 750;
    letter-spacing: 0.075em;
    opacity: 0.45;
}

.calc-step-label.is-result {
    margin-top: 0.75rem;
    padding-top: 0.35rem;
    border-top: 1px solid var(--ui-border-strong);
    opacity: 0.68;
}

.calc-light-divider {
    height: 1px;
    background: var(--ui-border);
    margin: 1rem 0;
    opacity: 0.65;
}

@media (max-width: 700px) {
    .calc-simple-entity {
        align-items: flex-start;
        flex-direction: column;
        gap: 0.15rem;
    }

    .calc-simple-entity-meta {
        white-space: normal;
    }
}

.results-process-divider {
    height: 1px;
    margin: 1.6rem 0 1.35rem 0;
    background: var(--ui-border);
    opacity: 0.7;
}

.results-goal-divider {
    height: 1px;
    margin: 2rem 0 1.6rem 0;
    background: var(--ui-border);
    opacity: 0.75;
}
        </style>
        """,
        unsafe_allow_html=True,
    )
