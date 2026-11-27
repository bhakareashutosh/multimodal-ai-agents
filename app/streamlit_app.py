"""Interactive Streamlit Dashboard for 'Building Agents with Eyes and Ears' Workshop."""

from __future__ import annotations

from pathlib import Path
import sys
import uuid

import streamlit as st

# Ensure repository root is importable when launched via `streamlit run app/streamlit_app.py`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agents.audio_agent import analyze_audio, run_live_voice_turn
from agents.document_agent import analyze_document
from agents.lab_assistant import SUPPORTED_LAB_ENVIRONMENTS, diagnose_lab_issue
from agents.root_agent import run_multi_agent_request
from agents.vision_agent import analyze_image
from app.components.sidebar import render_sidebar
from app.components.styles import inject_styles
from app.components.ui_cards import render_execution_trace, render_lab_report
from core.config import get_settings
from core.logging_utils import configure_logging
from evaluation.evaluator import evaluate_offline_capabilities
from memory.memory_manager import GLOBAL_MEMORY
from sample_data.generate_samples import generate_all_samples

st.set_page_config(
    page_title="Building Agents with Eyes & Ears — Gemini + ADK",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)

configure_logging()
inject_styles()

if "workshop_user_id" not in st.session_state:
    st.session_state["workshop_user_id"] = "workshop_student"
if "ui_session_id" not in st.session_state:
    st.session_state["ui_session_id"] = f"ui-{uuid.uuid4().hex[:8]}"

SAMPLE_SCREENSHOTS_DIR = REPO_ROOT / "sample_data" / "screenshots"
SAMPLE_AUDIO_DIR = REPO_ROOT / "sample_data" / "audio"
SAMPLE_DOCS_DIR = REPO_ROOT / "sample_data" / "documents"

if not SAMPLE_SCREENSHOTS_DIR.exists() or not any(SAMPLE_SCREENSHOTS_DIR.glob("*.png")):
    generate_all_samples()


def _require_key_banner() -> bool:
    settings = get_settings()
    if not settings.has_api_key:
        st.info(
            "**Gemini API Key Required for Live Inference:** Configure `GEMINI_API_KEY` in `.env` "
            "or paste a session key in the left sidebar (get one at https://aistudio.google.com/apikey)."
        )
        return False
    return True


def page_dashboard() -> None:
    st.markdown("<div class='section-eyebrow'>Hands-On Engineering Workshop</div>", unsafe_allow_html=True)
    st.title("Building Agents with Eyes and Ears")
    st.markdown(
        "Build modular AI agents that **SEE**, **HEAR**, **REASON**, and **ACT** safely using "
        "**Google Gemini (`gemini-3.8-flash`, `gemini-3.8-live`)** and **Google Agent Development Kit (ADK)**."
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            "<div class='dev-card'><span class='badge badge-blue'>EYES</span>"
            "<h4>Vision Agent</h4><p style='color:#94A3B8;font-size:0.88rem;'>"
            "Inspects screenshots, terminal errors, UI components, and cloud architecture diagrams.</p></div>",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            "<div class='dev-card'><span class='badge badge-green'>EARS</span>"
            "<h4>Audio & Live Voice</h4><p style='color:#94A3B8;font-size:0.88rem;'>"
            "Processes uploaded recordings via ADK and real-time voice via Gemini Live WebSockets.</p></div>",
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            "<div class='dev-card'><span class='badge badge-amber'>BRAIN</span>"
            "<h4>Document & Reasoning</h4><p style='color:#94A3B8;font-size:0.88rem;'>"
            "Reads PDFs/configs with citations and correlates multimodal signals into root causes.</p></div>",
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            "<div class='dev-card'><span class='badge badge-slate'>ACT + MEMORY</span>"
            "<h4>AI Lab Assistant</h4><p style='color:#94A3B8;font-size:0.88rem;'>"
            "3-stage ADK Workflow graph with read-only diagnostics, human approval gates, and SQLite memory.</p></div>",
            unsafe_allow_html=True,
        )

    col_arch, col_status = st.columns([3, 2])
    with col_arch:
        st.subheader("Google ADK Multi-Agent Architecture")
        st.code(
            """User Request (Text / Screenshot / Audio / PDF)
        │
        ▼
┌───────────────────────────────────────────┐
│  Root Coordinator (ADK LlmAgent)          │
│  + Dynamic sub_agents + ToolContext State │
└───┬───────────┬─────────────┬─────────────┘
    │           │             │
    ▼           ▼             ▼
Vision       Audio        Document       Reasoning
Specialist   Specialist   Specialist     Specialist
(Eyes)       (Ears)       (PDF/Logs)     (Brain)
    │           │             │             │
    └───────────┴──────┬──────┴─────────────┘
                       ▼
     Read-Only Diagnostic Tools & KB Search
     + Human Approval Gate + SQLite Memory""",
            language="text",
        )

    with col_status:
        st.subheader("System Verification")
        settings = get_settings()
        st.markdown(
            f"- **Default Multimodal Model:** `{settings.default_model}`\n"
            f"- **Lightweight Model:** `{settings.lite_model}`\n"
            f"- **Reasoning Model:** `{settings.reasoning_model}`\n"
            f"- **Gemini Live Voice Model:** `{settings.live_model}`\n"
            f"- **Max Agent Loop Steps:** `{settings.max_agent_steps}`\n"
            f"- **Host Shell Execution:** `Disabled (Read-Only / Simulated)`"
        )
        if st.button("Run Offline Subsystem Self-Check"):
            metrics = evaluate_offline_capabilities()
            st.success(
                f"KB Top-1 Accuracy: {metrics['kb_top1_accuracy']*100:.0f}% | "
                f"Command Safety Accuracy: {metrics['command_safety_accuracy']*100:.0f}% | "
                f"PDF Reader Verified: {metrics['pdf_extraction_verified']} ({metrics['latency_ms']} ms)"
            )


def page_vision_playground() -> None:
    st.markdown("<div class='section-eyebrow'>Vision Specialist — Eyes</div>", unsafe_allow_html=True)
    st.header("Vision Playground")
    st.caption("Upload a terminal screenshot, UI capture, or architecture diagram — or pick a built-in workshop sample.")

    samples = sorted(p.name for p in SAMPLE_SCREENSHOTS_DIR.glob("*.png"))
    col_in, col_out = st.columns([1, 1])

    with col_in:
        source_mode = st.radio("Input Source", ["Upload Image", "Built-in Workshop Screenshot"], horizontal=True)
        img_bytes: bytes | None = None
        img_name = "screenshot.png"

        if source_mode == "Upload Image":
            uploaded = st.file_uploader("Upload PNG, JPG, WEBP, or GIF", type=["png", "jpg", "jpeg", "webp", "gif"])
            if uploaded:
                img_bytes = uploaded.getvalue()
                img_name = uploaded.name
        else:
            picked = st.selectbox("Select Sample Screenshot", samples)
            if picked:
                p = SAMPLE_SCREENSHOTS_DIR / picked
                img_bytes = p.read_bytes()
                img_name = p.name

        prompt = st.text_area(
            "Analysis Prompt",
            value="Describe what is shown, identify any error, explain the likely cause, and suggest troubleshooting steps and safe read-only commands.",
            height=95,
        )
        if img_bytes:
            st.image(img_bytes, caption=f"Preview: {img_name}", width="stretch")

        run_btn = st.button("Run ADK Vision Analysis", type="primary", disabled=img_bytes is None)

    with col_out:
        if run_btn and img_bytes:
            if not _require_key_banner():
                return
            with st.spinner("Running ADK Vision Agent..."):
                try:
                    result, trace = analyze_image(
                        image_bytes=img_bytes,
                        filename=img_name,
                        prompt=prompt,
                        user_id=st.session_state["workshop_user_id"],
                        session_id=f"{st.session_state['ui_session_id']}_vision",
                    )
                    render_execution_trace(trace)
                    st.markdown(f"### Identified Error: `{result.identified_error or 'None (Informational / Diagram)'}`")
                    st.markdown(f"**Severity:** `{result.severity.upper()}` &nbsp;|&nbsp; **Confidence:** `{result.confidence:.2f}`")
                    st.markdown(f"**What the Agent Sees:**\n\n{result.visual_description}")
                    st.markdown(f"**Likely Cause:**\n\n{result.likely_cause}")

                    if result.detected_text_or_logs:
                        with st.expander("Extracted Terminal / UI Text", expanded=True):
                            for line in result.detected_text_or_logs:
                                st.code(line, language="text")

                    st.markdown("#### Troubleshooting Steps")
                    for i, step in enumerate(result.troubleshooting_steps, 1):
                        st.markdown(f"**{i}.** {step}")

                    if result.recommended_commands:
                        st.markdown("#### Recommended Read-Only Commands")
                        for cmd in result.recommended_commands:
                            st.code(cmd, language="bash")
                except Exception as exc:
                    st.error(str(exc))


def page_audio_playground() -> None:
    st.markdown("<div class='section-eyebrow'>Prerecorded Audio Specialist — Ears</div>", unsafe_allow_html=True)
    st.header("Audio Playground")
    st.caption(
        "Analyze prerecorded WAV, MP3, OGG, FLAC, or M4A audio clips with the ADK Audio Agent. "
        "(For real-time bidirectional WebSocket conversations, visit **Voice Playground**.)"
    )

    samples = sorted(p.name for p in SAMPLE_AUDIO_DIR.glob("*.wav"))
    col_in, col_out = st.columns([1, 1])

    with col_in:
        source_mode = st.radio("Audio Source", ["Upload Audio File", "Built-in Spoken Incident Clip"], horizontal=True)
        audio_bytes: bytes | None = None
        audio_name = "audio.wav"

        if source_mode == "Upload Audio File":
            uploaded = st.file_uploader("Upload WAV, MP3, OGG, FLAC, or M4A", type=["wav", "mp3", "ogg", "flac", "m4a"])
            if uploaded:
                audio_bytes = uploaded.getvalue()
                audio_name = uploaded.name
        else:
            picked = st.selectbox("Select Sample Audio", samples)
            if picked:
                p = SAMPLE_AUDIO_DIR / picked
                audio_bytes = p.read_bytes()
                audio_name = p.name

        if audio_bytes:
            st.audio(audio_bytes)

        prompt = st.text_area(
            "Processing Instruction",
            value="Transcribe this audio, summarize it, list all technical details and spoken questions, and provide a clear engineering answer.",
            height=90,
        )
        run_btn = st.button("Process Audio with ADK", type="primary", disabled=audio_bytes is None)

    with col_out:
        if run_btn and audio_bytes:
            if not _require_key_banner():
                return
            with st.spinner("Running ADK Audio Agent..."):
                try:
                    result, trace = analyze_audio(
                        audio_bytes=audio_bytes,
                        filename=audio_name,
                        prompt=prompt,
                        user_id=st.session_state["workshop_user_id"],
                        session_id=f"{st.session_state['ui_session_id']}_audio",
                    )
                    render_execution_trace(trace)
                    st.markdown("#### Transcription")
                    st.info(result.transcript)
                    st.markdown(f"**Summary:** {result.summary} *(Language: `{result.detected_language}`)*")
                    if result.extracted_technical_details:
                        st.markdown("**Extracted Technical Entities:** " + ", ".join(f"`{d}`" for d in result.extracted_technical_details))
                    if result.spoken_questions:
                        st.markdown("#### Detected Spoken Questions")
                        for q in result.spoken_questions:
                            st.markdown(f"- {q}")
                    st.markdown("#### AI Engineering Response")
                    st.markdown(result.recommended_response)
                except Exception as exc:
                    st.error(str(exc))


def page_document_playground() -> None:
    st.markdown("<div class='section-eyebrow'>Technical Document & Config Specialist</div>", unsafe_allow_html=True)
    st.header("Document Playground")
    st.caption("Upload PDF runbooks, logs, YAML manifests, or config files and ask grounded technical questions.")

    samples = sorted(p.name for p in SAMPLE_DOCS_DIR.iterdir() if p.is_file())
    col_in, col_out = st.columns([1, 1])

    with col_in:
        source_mode = st.radio("Document Source", ["Upload Document", "Built-in Sample Runbook / Config"], horizontal=True)
        doc_bytes: bytes | None = None
        doc_name = "document.pdf"

        if source_mode == "Upload Document":
            uploaded = st.file_uploader(
                "Upload PDF, TXT, MD, LOG, YAML, JSON, or CONF",
                type=["pdf", "txt", "md", "log", "yaml", "yml", "json", "conf"],
            )
            if uploaded:
                doc_bytes = uploaded.getvalue()
                doc_name = uploaded.name
        else:
            picked = st.selectbox("Select Sample Document", samples)
            if picked:
                p = SAMPLE_DOCS_DIR / picked
                doc_bytes = p.read_bytes()
                doc_name = p.name
                if p.suffix.lower() != ".pdf":
                    with st.expander(f"Preview {p.name}"):
                        st.code(p.read_text(encoding="utf-8"), language="nginx" if p.suffix == ".conf" else "text")

        question = st.text_area(
            "Question about Document",
            value="Summarize this document, extract critical configuration values or errors, and cite page or line numbers.",
            height=95,
        )
        run_btn = st.button("Analyze Document with ADK", type="primary", disabled=doc_bytes is None)

    with col_out:
        if run_btn and doc_bytes:
            if not _require_key_banner():
                return
            with st.spinner("Running ADK Document Agent..."):
                try:
                    result, trace = analyze_document(
                        doc_bytes=doc_bytes,
                        filename=doc_name,
                        question=question,
                        user_id=st.session_state["workshop_user_id"],
                        session_id=f"{st.session_state['ui_session_id']}_doc",
                    )
                    render_execution_trace(trace)
                    st.markdown(f"### {result.document_title_or_type}")
                    st.markdown(f"**Summary:** {result.summary}")
                    st.markdown("#### Grounded Answer")
                    st.markdown(result.answer)

                    if result.extracted_configs_and_errors:
                        st.markdown("#### Extracted Configuration Values & Errors")
                        for item in result.extracted_configs_and_errors:
                            st.markdown(f"- `{item}`" if len(item) < 90 else f"- {item}")

                    if result.supporting_references:
                        st.markdown("#### Supporting References")
                        for ref in result.supporting_references:
                            st.caption(f"• {ref}")
                except Exception as exc:
                    st.error(str(exc))


def page_multi_agent_playground() -> None:
    st.markdown("<div class='section-eyebrow'>ADK Root Coordinator + Specialized Sub-Agents</div>", unsafe_allow_html=True)
    st.header("Multi-Agent Playground")
    st.caption(
        "Submit a natural-language engineering request (with optional multimodal attachments) and watch "
        "`multimodal_root_coordinator` delegate across Vision, Audio, Document, Reasoning, and Diagnostic Tools."
    )

    prompt = st.text_area(
        "Natural-Language Request",
        value=(
            "Remember that my preferred cluster platform is Kubernetes. "
            "Check our `kubernetes_production_runbook.pdf` reference document for `payment-api` port and memory settings, "
            "and suggest safe diagnostic commands if `payment-api` hits ImagePullBackOff."
        ),
        height=110,
    )

    with st.expander("Optional Multimodal Attachments (Image / Audio / Document)"):
        ca, cb, cc = st.columns(3)
        img_up = ca.file_uploader("Attach Image", type=["png", "jpg", "jpeg", "webp"], key="ma_img")
        aud_up = cb.file_uploader("Attach Audio", type=["wav", "mp3", "ogg"], key="ma_aud")
        doc_up = cc.file_uploader("Attach Document", type=["pdf", "txt", "md", "conf", "yaml"], key="ma_doc")

    if st.button("Execute Multi-Agent Workflow", type="primary"):
        if not _require_key_banner():
            return
        with st.spinner("Coordinating ADK agents and tools..."):
            try:
                response_text, trace = run_multi_agent_request(
                    prompt=prompt,
                    image_upload=(img_up.getvalue(), img_up.name) if img_up else None,
                    audio_upload=(aud_up.getvalue(), aud_up.name) if aud_up else None,
                    document_upload=(doc_up.getvalue(), doc_up.name) if doc_up else None,
                    user_id=st.session_state["workshop_user_id"],
                    session_id=f"{st.session_state['ui_session_id']}_multi",
                )
                render_execution_trace(trace)
                st.markdown("### Coordinated Multi-Agent Answer")
                st.markdown(response_text)
            except Exception as exc:
                st.error(str(exc))


def page_lab_assistant() -> None:
    st.markdown("<div class='section-eyebrow'>Flagship Capstone — 3-Stage ADK Workflow</div>", unsafe_allow_html=True)
    st.header("AI DevOps Lab Assistant")
    st.caption(
        "Upload a lab failure screenshot (ImagePullBackOff, CrashLoopBackOff, Docker daemon, Disk full, "
        "Permission denied, Systemd failure, Nginx `[emerg]`, or Pod scheduling) for a beginner-friendly troubleshooting report."
    )

    samples = [p.name for p in sorted(SAMPLE_SCREENSHOTS_DIR.glob("*.png")) if not p.name.startswith("06_")]
    col_left, col_right = st.columns([2, 3])

    with col_left:
        environment = st.selectbox("Technical Lab Environment", list(SUPPORTED_LAB_ENVIRONMENTS), index=2)
        src = st.radio("Lab Screenshot Source", ["Built-in Lab Failure Scenario", "Upload My Lab Screenshot"], horizontal=True)

        img_bytes: bytes | None = None
        img_name = "lab_screenshot.png"
        if src == "Upload My Lab Screenshot":
            up = st.file_uploader("Upload Lab Terminal Screenshot", type=["png", "jpg", "jpeg", "webp"])
            if up:
                img_bytes = up.getvalue()
                img_name = up.name
        else:
            chosen = st.selectbox("Choose Failure Scenario", samples)
            if chosen:
                p = SAMPLE_SCREENSHOTS_DIR / chosen
                img_bytes = p.read_bytes()
                img_name = p.name

        if img_bytes:
            st.image(img_bytes, caption=f"Lab Input: {img_name}", width="stretch")

        notes = st.text_area(
            "Optional Student Notes / Extra Terminal Context",
            placeholder="e.g., I just updated the image tag in deployment.yaml and applied it to my lab namespace...",
            height=85,
        )
        diagnose_btn = st.button("Diagnose Lab Problem", type="primary")

    with col_right:
        if diagnose_btn:
            if not _require_key_banner():
                return
            with st.spinner("Running Vision Extractor -> Diagnostic Investigator -> Reasoning Report Synthesizer..."):
                try:
                    report, trace = diagnose_lab_issue(
                        image_bytes=img_bytes,
                        filename=img_name,
                        environment=environment,
                        student_notes=notes,
                        user_id=st.session_state["workshop_user_id"],
                        session_id="ui_lab_session",
                    )
                    render_execution_trace(trace)
                    render_lab_report(report)
                except Exception as exc:
                    st.error(str(exc))

        past = GLOBAL_MEMORY.long_term.search_incidents(
            user_id=st.session_state["workshop_user_id"],
            limit=5,
        )
        if past:
            with st.expander(f"Previously Diagnosed Lab Issues in SQLite Memory ({len(past)})"):
                for inc in past:
                    st.markdown(
                        f"- **[{inc['environment']}] `{inc['error_signature']}`** *(recorded {inc['created_at']})*  \n"
                        f"  Root cause: {inc['root_cause']}"
                    )


def page_voice_playground() -> None:
    st.markdown("<div class='section-eyebrow'>Real-Time Bidirectional Streaming — Gemini Live API</div>", unsafe_allow_html=True)
    st.header("Voice Playground (Gemini Live)")

    settings = get_settings()
    st.markdown(
        f"""
        <div class="dev-card">
            <span class="badge badge-blue">MODEL: {settings.live_model}</span>
            <span class="badge badge-slate">PROTOCOL: WebSockets (v1beta)</span>
            <span class="badge badge-green">INPUT: 16kHz PCM16</span>
            <span class="badge badge-green">OUTPUT: 24kHz Native Audio + Live Transcripts</span>
            <p style="margin-top:0.65rem;margin-bottom:0;color:#94A3B8;font-size:0.88rem;">
                <strong>Architectural Distinction & Browser Limitations:</strong> Unlike the prerecorded Audio Playground
                (which sends static files to an ADK <code>LlmAgent</code>), this playground opens a live WebSocket session via
                <code>client.aio.live.connect(model="{settings.live_model}")</code>. Because Streamlit runs server-side over HTTP,
                microphone turns are captured cleanly with <code>st.audio_input</code>, converted to 16kHz mono PCM, streamed over
                the Gemini Live WebSocket with Hybrid VAD (<code>audio_stream_end=True</code>), and played back at 24kHz.
                For continuous sub-second WebRTC barge-in directly in a browser, pair Gemini Live with ephemeral tokens or LiveKit/Pipecat
                (uncompressed audio sessions cap at 15 minutes).
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_mic, col_resp = st.columns(2)
    with col_mic:
        st.subheader("1. Speak or Type into Live Session")
        mic_recording = st.audio_input("Record a spoken DevOps question with your microphone")
        fallback_text = st.text_input(
            "Or send a live text turn over the Gemini Live WebSocket (returns spoken audio):",
            placeholder="e.g., Explain CrashLoopBackOff in three short sentences.",
        )
        send_live = st.button("Send Turn to Gemini Live", type="primary")

    with col_resp:
        st.subheader("2. Live Session Status & Spoken Reply")
        if send_live:
            if not _require_key_banner():
                return
            wav_bytes = mic_recording.getvalue() if mic_recording is not None else None
            if not wav_bytes and not fallback_text.strip():
                st.warning("Record a voice clip above or type a message first.")
                return

            with st.spinner(f"Streaming over WebSocket to `{settings.live_model}`..."):
                try:
                    live_res = run_live_voice_turn(
                        wav_audio_bytes=wav_bytes,
                        text_message=fallback_text if not wav_bytes else None,
                    )
                    st.markdown(
                        f"<span class='badge badge-green'>STATE: {live_res.connection_state.upper()}</span> "
                        f"<span class='badge badge-slate'>LATENCY: {live_res.latency_ms:.0f} ms</span>",
                        unsafe_allow_html=True,
                    )
                    if live_res.input_transcript:
                        st.markdown(f"**Your Transcript:** {live_res.input_transcript}")
                    if live_res.audio_wav_bytes:
                        st.markdown("**Gemini Spoken Response (24kHz Audio):**")
                        st.audio(live_res.audio_wav_bytes, format="audio/wav")
                    if live_res.output_transcript:
                        st.markdown(f"**Output Transcript:**\n\n{live_res.output_transcript}")
                except Exception as exc:
                    st.error(str(exc))
        else:
            st.caption("Connection Status: `Idle — Ready to connect on turn submission`")


active_section = render_sidebar()
if active_section == "Dashboard":
    page_dashboard()
elif active_section == "Vision Playground":
    page_vision_playground()
elif active_section == "Audio Playground":
    page_audio_playground()
elif active_section == "Document Playground":
    page_document_playground()
elif active_section == "Multi-Agent Playground":
    page_multi_agent_playground()
elif active_section == "AI Lab Assistant":
    page_lab_assistant()
elif active_section == "Voice Playground":
    page_voice_playground()
