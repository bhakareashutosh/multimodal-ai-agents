# System Architecture

This repository implements a real, modular multimodal agent system using **Google Agent Development Kit (`google-adk`)** and the **Google Gen AI SDK (`google-genai`)**.

---

## 1. Multi-Agent Coordination (`agents/root_agent.py`)

`multimodal_root_coordinator` is a Google ADK `LlmAgent` configured with four specialized `sub_agents` plus shared diagnostic and memory tools. Because ADK `sub_agents` share the underlying `Session` event stream, multimodal binary `types.Part.from_bytes` attachments (screenshots, WAV/MP3 recordings, PDFs) remain accessible when control transfers from the Root Coordinator to a specialist.

```mermaid
flowchart TD
    User["User Request (Text / Image / Audio / PDF)"] --> Validation["Safety & Input Preprocessor (core/safety.py)"]
    Validation --> Root["Root Coordinator (ADK LlmAgent)"]

    Root --> Vision["vision_specialist (Eyes)"]
    Root --> Audio["audio_specialist (Ears)"]
    Root --> Doc["document_specialist (PDF & Logs)"]
    Root --> Brain["reasoning_specialist (Brain)"]

    Vision --> Tools["Read-Only Diagnostic & KB Tools"]
    Audio --> Tools
    Doc --> DocTool["Safe Local Reference Reader"]
    Brain --> Tools
    Root --> MemTools["ToolContext Memory Tools"]

    Tools --> Approval["Human Approval Gate (State-Changing Fixes)"]
    MemTools --> SQLite[("SQLite Long-Term Memory")]
    Approval --> Final["Structured Response + Execution Trace"]
```

---

## 2. Deterministic Lab Assistant Workflow (`agents/lab_assistant/agent.py`)

For the flagship **AI DevOps Lab Assistant**, reliability matters more than open-ended routing. It is implemented as a 3-stage Google ADK **`Workflow`** graph (`devops_lab_assistant_pipeline` using `from google.adk.workflow import START, Workflow`) passing structured findings through `session.state` via `output_key`:

```mermaid
sequenceDiagram
    participant Student as Workshop Student
    participant S1 as Stage 1: vision_evidence_extractor
    participant S2 as Stage 2: diagnostic_investigator
    participant Tools as Read-Only KB & Safety Gate
    participant S3 as Stage 3: troubleshooting_report_synthesizer
    participant DB as SQLite Memory

    Student->>S1: Screenshot + Lab Environment (Linux/Docker/K8s/OpenShift)
    S1->>S2: session.state["visual_findings"]
    S2->>Tools: search_troubleshooting_kb() & suggest_diagnostic_commands()
    Tools-->>S2: Verified read-only commands & approval ticket
    S2->>S3: session.state["diagnostic_investigation"]
    S3->>Student: Validated LabTroubleshootingReport (Pydantic JSON)
    S3->>DB: Store sanitized incident summary (no raw image bytes)
```

After Stage 3 produces the `LabTroubleshootingReport` Pydantic model, `_enforce_report_command_safety()` runs deterministic regex checks (`core/safety.py`) over every recommended CLI command to guarantee `read_only` and `requires_approval` flags are accurate.

---

## 3. Prerecorded Audio vs. Real-Time Gemini Live Voice

Audio capabilities are intentionally split into two distinct architectures:

| Capability | Module | Underlying API | Best For |
|---|---|---|---|
| **Prerecorded Audio Analysis** | `agents/audio_agent/agent.py` | ADK `LlmAgent` + `Part.from_bytes` (`gemini-3.8-flash`) | Voicemail triage, incident call summaries, structured JSON entity extraction |
| **Real-Time Bidirectional Voice** | `agents/audio_agent/live_voice.py` | `client.aio.live.connect` over WebSockets (`gemini-3.8-live`) | Low-latency spoken mentorship, 16kHz PCM input -> 24kHz native audio output + live transcripts |

---

## 4. Memory Architecture (`memory/`)

1. **Short-Term Session Memory**:
   - Native ADK `InMemorySessionService` preserves turn-by-turn `Event` history and `tool_context.state`.
   - `ShortTermMemory` maintains redacted UI/API conversation turns and active troubleshooting context (`environment`, `last_problem`, `confidence`).
2. **Long-Term Persistent Memory (`memory/database.py`)**:
   - SQLite (WAL mode) stores three tables: `user_preferences`, `past_incidents`, and `session_snapshots`.
   - **Privacy by default**: Raw binary screenshots, audio clips, and PDFs are **never** written to SQLite (`STORE_RAW_UPLOADS=false`), and all text fields pass through `redact_secrets()`.

---

## 5. Cost & Reliability Engineering (`core/cost_tracker.py`)

- **Configurable Model Tiers**: `GEMINI_LITE_MODEL` (`gemini-3.5-flash-lite`) for lightweight tasks, `GEMINI_DEFAULT_MODEL` (`gemini-3.8-flash`) for multimodal analysis, and `GEMINI_REASONING_MODEL` (upgradeable to `gemini-4-argon`) for deep root-cause synthesis.
- **Image Downscaling**: `preprocess_image_bytes()` caps large screenshots at `MAX_IMAGE_DIMENSION` (default `1280px`) using Lanczos resampling to avoid excessive vision token consumption.
- **Content-Addressed Caching**: `ResponseCache` hashes `(agent, model, prompt, media_bytes)` with SHA-256 to eliminate duplicate model invocations during demos.
- **Loop & Retry Controls**: `RunConfig(max_llm_calls=MAX_AGENT_STEPS)` caps agent turns, while `run_with_retry_async` applies exponential backoff with jitter on HTTP 429/503 responses.
