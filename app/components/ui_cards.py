"""UI rendering helpers for agent execution traces, structured reports, and safety badges."""

from __future__ import annotations

import streamlit as st

from core.schemas import AgentExecutionTrace, LabTroubleshootingReport


def render_execution_trace(trace: AgentExecutionTrace) -> None:
    """Render a compact developer telemetry bar showing agents, tools, tokens, latency, and cost."""
    agents_html = " &rarr; ".join(
        f"<span class='badge badge-blue'>{a}</span>" for a in trace.agents_involved
    )
    cache_badge = (
        "<span class='badge badge-green'>CACHE HIT</span>"
        if trace.cached
        else f"<span class='badge badge-slate'>{trace.model_used}</span>"
    )
    st.markdown(
        f"""
        <div class="telemetry-bar">
            <strong>Execution Trace:</strong> {agents_html} {cache_badge}<br/>
            Latency: <strong>{trace.latency_ms:.1f} ms</strong> &nbsp;|&nbsp;
            Tokens: <strong>{trace.input_tokens} in / {trace.output_tokens} out</strong> &nbsp;|&nbsp;
            Est. Cost: <strong>${trace.estimated_cost_usd:.6f}</strong> &nbsp;|&nbsp;
            Tool Calls: <strong>{len(trace.tools_called)}</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if trace.tools_called:
        with st.expander(f"Inspect ADK Tool Activity ({len(trace.tools_called)} call(s))"):
            for idx, item in enumerate(trace.tools_called, 1):
                st.markdown(f"**{idx}. `{item['tool']}`** (invoked by `{item['agent']}`)")
                if item.get("args"):
                    st.json(item["args"])


def render_lab_report(report: LabTroubleshootingReport) -> None:
    """Render the full structured `LabTroubleshootingReport` with copyable commands and safety badges."""
    conf_class = {
        "high": "badge-green",
        "medium": "badge-amber",
        "low": "badge-red",
    }.get(report.confidence_level, "badge-slate")

    approval_badge = (
        "<span class='badge badge-amber'>HUMAN APPROVAL REQUIRED FOR FIX</span>"
        if report.requires_human_approval
        else "<span class='badge badge-green'>READ-ONLY DIAGNOSTICS</span>"
    )

    st.markdown(
        f"""
        <div class="dev-card-accent">
            <div class="section-eyebrow">{report.environment} Lab Diagnosis</div>
            <h3 style="margin-top:0.2rem;margin-bottom:0.5rem;">{report.problem_identification}</h3>
            <span class="badge {conf_class}">Confidence: {report.confidence_level.upper()}</span>
            {approval_badge}
            <p style="margin-top:0.75rem;margin-bottom:0;color:#E2E8F0;">
                {report.beginner_friendly_explanation}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_ev, col_rc = st.columns(2)
    with col_ev:
        st.markdown("#### Evidence Extracted from Screenshot / Input")
        for ev in report.evidence_from_input:
            st.markdown(f"- `{ev}`" if len(ev) < 95 else f"- {ev}")
    with col_rc:
        st.markdown("#### Likely Root Cause(s)")
        for rc in report.possible_root_causes:
            st.markdown(f"- {rc}")

    st.markdown("#### Copyable Diagnostic Commands (Host Execution Disabled)")
    for cmd in report.diagnostic_commands:
        tag = "READ-ONLY" if cmd.read_only else "REQUIRES HUMAN APPROVAL"
        badge_cls = "badge-green" if cmd.read_only else "badge-amber"
        st.markdown(
            f"<span class='badge {badge_cls}'>{tag}</span> <span style='color:#94A3B8;font-size:0.88rem;'>{cmd.purpose}</span>",
            unsafe_allow_html=True,
        )
        st.code(cmd.command, language="bash")

    col_sol, col_prev = st.columns(2)
    with col_sol:
        st.markdown("#### Step-by-Step Solution")
        for idx, step in enumerate(report.step_by_step_solution, 1):
            st.markdown(f"**{idx}.** {step}")
    with col_prev:
        st.markdown("#### Prevention Tips & Assumptions")
        for tip in report.prevention_tips:
            st.markdown(f"- {tip}")
        if report.assumptions:
            st.caption("Assumptions: " + " | ".join(report.assumptions))

    if report.requires_human_approval:
        st.warning(
            f"**Safety Gate:** {report.approval_reason or 'Applying state-changing fixes requires your explicit review before running in your lab terminal.'}"
        )
