"""Sidebar navigation, session runtime configuration, memory inspector, and cost summary."""

from __future__ import annotations

import os
import streamlit as st

from core.config import get_settings
from core.cost_tracker import GLOBAL_COST_TRACKER, GLOBAL_RESPONSE_CACHE
from memory.memory_manager import GLOBAL_MEMORY

NAVIGATION_SECTIONS = [
    "Dashboard",
    "Vision Playground",
    "Audio Playground",
    "Document Playground",
    "Multi-Agent Playground",
    "AI Lab Assistant",
    "Voice Playground",
]


def render_sidebar() -> str:
    """Render sidebar navigation and developer controls; returns active section title."""
    with st.sidebar:
        st.markdown(
            "<div class='section-eyebrow'>Google Gemini + ADK</div>"
            "<h2 style='margin-top:0;margin-bottom:0.2rem;'>Agents with Eyes & Ears</h2>"
            "<p style='color:#94A3B8;font-size:0.84rem;margin-bottom:1rem;'>Multimodal AI Engineering Workshop</p>",
            unsafe_allow_html=True,
        )

        selected = st.radio("Navigation", NAVIGATION_SECTIONS, label_visibility="collapsed")
        st.divider()

        settings = get_settings()
        if settings.has_api_key:
            st.markdown("<span class='badge badge-green'>GEMINI API KEY READY</span>", unsafe_allow_html=True)
        else:
            st.markdown("<span class='badge badge-amber'>API KEY NOT SET</span>", unsafe_allow_html=True)
            session_key = st.text_input(
                "Enter Session GEMINI_API_KEY",
                type="password",
                help="Stored only in memory for this local process; never logged or saved to disk.",
            )
            if session_key and session_key.strip():
                os.environ["GEMINI_API_KEY"] = session_key.strip()
                os.environ["GOOGLE_API_KEY"] = session_key.strip()
                st.rerun()

        with st.expander("Model Configuration", expanded=False):
            current_default = os.getenv("GEMINI_DEFAULT_MODEL", settings.default_model)
            model_choice = st.selectbox(
                "Multimodal Model",
                options=["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-4-argon"],
                index=["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-4-argon"].index(current_default)
                if current_default in {"gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-4-argon"}
                else 0,
            )
            os.environ["GEMINI_DEFAULT_MODEL"] = model_choice
            st.caption(f"Live Voice: `{settings.live_model}`")

        summary = GLOBAL_COST_TRACKER.summary()
        with st.expander("Cost & Token Telemetry", expanded=True):
            c1, c2 = st.columns(2)
            c1.metric("Requests", summary["total_requests"])
            c2.metric("Cache Hits", summary["cache_hits"])
            st.caption(
                f"Tokens: `{summary['total_input_tokens']}` in / `{summary['total_output_tokens']}` out\n\n"
                f"Est. Spend: **`${summary['total_estimated_cost_usd']:.6f}`**"
            )
            if st.button("Reset Telemetry & Cache", width="stretch"):
                GLOBAL_COST_TRACKER.reset()
                GLOBAL_RESPONSE_CACHE.clear()
                st.rerun()

        with st.expander("SQLite Memory Controls", expanded=False):
            user_id = st.session_state.get("workshop_user_id", "workshop_student")
            prefs = GLOBAL_MEMORY.long_term.get_preferences(user_id)
            incidents = GLOBAL_MEMORY.long_term.search_incidents(user_id=user_id, limit=5)
            st.caption(f"User: `{user_id}` | Prefs: `{len(prefs)}` | Incidents: `{len(incidents)}`")
            if st.button("Clear My Stored Memory", width="stretch"):
                GLOBAL_MEMORY.long_term.clear_user_data(user_id)
                GLOBAL_MEMORY.short_term.clear_session("ui_lab_session")
                st.success("Cleared persisted SQLite memory.")

    return selected
