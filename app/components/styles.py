"""Modern dark developer-tool styling for the Streamlit Multimodal AI Dashboard."""

import streamlit as st

CUSTOM_CSS = """
<style>
    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 2.5rem;
        max-width: 1280px;
    }
    .dev-card {
        background: #111827;
        border: 1px solid #1F2937;
        border-radius: 10px;
        padding: 1.15rem 1.3rem;
        margin-bottom: 1rem;
    }
    .dev-card-accent {
        background: linear-gradient(135deg, #0F172A 0%, #111827 100%);
        border: 1px solid #1E3A5F;
        border-left: 4px solid #38BDF8;
        border-radius: 10px;
        padding: 1.2rem 1.4rem;
        margin-bottom: 1.1rem;
    }
    .badge {
        display: inline-block;
        padding: 0.18rem 0.58rem;
        border-radius: 6px;
        font-size: 0.76rem;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-weight: 600;
        margin-right: 0.4rem;
        margin-bottom: 0.25rem;
    }
    .badge-blue { background: #0C4A6E; color: #7DD3FC; border: 1px solid #0369A1; }
    .badge-green { background: #064E3B; color: #6EE7B7; border: 1px solid #047857; }
    .badge-amber { background: #78350F; color: #FCD34D; border: 1px solid #B45309; }
    .badge-red { background: #7F1D1D; color: #FCA5A5; border: 1px solid #B91C1C; }
    .badge-slate { background: #1E293B; color: #CBD5E1; border: 1px solid #334155; }
    .telemetry-bar {
        background: #0F172A;
        border: 1px solid #1E293B;
        border-radius: 8px;
        padding: 0.65rem 0.95rem;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 0.80rem;
        color: #94A3B8;
        margin-top: 0.75rem;
        margin-bottom: 0.75rem;
    }
    .section-eyebrow {
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-size: 0.73rem;
        color: #38BDF8;
        font-weight: 700;
        margin-bottom: 0.2rem;
    }
</style>
"""


def inject_styles() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
