# Building Agents with Eyes and Ears: A Multimodal AI Workshop

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Google ADK](https://img.shields.io/badge/Google_ADK-2.15%2B-4285F4?logo=google&logoColor=white)](https://google.github.io/adk-docs/)
[![Google GenAI SDK](https://img.shields.io/badge/google--genai-2.30%2B-34A853?logo=google&logoColor=white)](https://ai.google.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B.svg)](LICENSE)

A complete, hands-on engineering repository demonstrating how to design, orchestrate, evaluate, and deploy AI agents that **SEE**, **HEAR**, **REASON**, and **ACT** safely using **Google Gemini** (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-3.8-live`) and **Google Agent Development Kit (ADK)**.

---

## Workshop Introduction

Modern engineering problems rarely arrive as clean text prompts. A student or SRE debugging a broken cluster faces **terminal screenshots**, **spoken incident descriptions**, **multi-page PDF runbooks**, and **configuration files**—all while needing strict safety guarantees that an AI assistant will never run destructive commands on a live host.

In this workshop, you will progress step-by-step from a 50-line ADK text agent to a full **3-stage Multi-Agent AI DevOps Lab Assistant** with persistent SQLite memory, human-in-the-loop approval gates, cost telemetry, FastAPI REST endpoints, and a dark-mode Streamlit dashboard.

---

## Key Features

- **Vision Specialist Agent (*Eyes*)**: Analyzes screenshots, terminal logs, UI panels, and cloud architecture diagrams with automatic token-saving image downscaling and Pydantic structured output (`VisionAnalysisResult`).
- **Audio Specialist Agent (*Ears*) + Gemini Live API**: Clearly separates **prerecorded audio file analysis** (`LlmAgent` + `Part.from_bytes`) from **real-time bidirectional WebSocket voice streaming** (`client.aio.live.connect` on `gemini-3.8-live` with 16kHz PCM input and 24kHz spoken output).
- **Document Specialist Agent**: Combines native Gemini multimodal PDF comprehension with line-numbered configuration parsing to answer technical questions with `[Page]` and `[Line]` citations.
- **Reasoning Specialist Agent (*Brain*)**: Synthesizes visual, audio, and document signals into evidence-backed root causes with explicit assumptions and calibrated confidence—without exposing raw chain-of-thought.
- **Flagship AI DevOps Lab Assistant**: Built on ADK's `Workflow` graph (`START` -> `vision_evidence_extractor` -> `diagnostic_investigator` -> `troubleshooting_report_synthesizer`), diagnosing **Linux**, **Docker**, **Kubernetes**, and **OpenShift** failures in beginner-friendly language.
- **Dynamic Multi-Agent Coordinator**: `multimodal_root_coordinator` delegates dynamically across specialized ADK `sub_agents` and `ToolContext`-aware tools.
- **Two-Tier Memory**: Short-term ADK session context + transparent, privacy-safe SQLite long-term memory (`user_preferences`, `past_incidents`, `session_snapshots`).
- **Built-In Cost & Safety Engineering**: Configurable model tiers, SHA-256 response caching, exponential backoff retries, magic-byte upload verification, secret-redacted logging, zero host shell execution, and a `HumanApprovalGate`.

---

## System Architecture

```mermaid
flowchart TD
    Input["User Input (Text / Screenshot / Audio / PDF)"] --> Guardrails["Upload & Prompt Safety Validation"]
    Guardrails --> Mode{"Execution Mode"}

    Mode -->|"Dynamic Routing"| Root["Root Coordinator (ADK LlmAgent)"]
    Mode -->|"Deterministic Lab Workflow"| Seq["AI Lab Assistant (ADK Workflow)"]
    Mode -->|"Low-Latency Voice"| Live["Gemini Live WebSocket (gemini-3.8-live)"]

    Root --> V["vision_specialist"]
    Root --> A["audio_specialist"]
    Root --> D["document_specialist"]
    Root --> R["reasoning_specialist"]

    Seq --> S1["1. vision_evidence_extractor"]
    S1 --> S2["2. diagnostic_investigator"]
    S2 --> S3["3. troubleshooting_report_synthesizer"]

    V & A & R & S2 --> Tools["Read-Only Diagnostic & Runbook KB Tools"]
    Tools --> Gate["Human Approval Gate"]
    Root & S3 --> Memory[("SQLite Long-Term Memory")]
```

See [docs/architecture.md](docs/architecture.md) for sequence diagrams and state-passing details.

---

## Technology Stack

| Layer | Technology |
|---|---|
| **Language** | Python 3.11+ |
| **Agent Framework** | Google Agent Development Kit (`google-adk >= 2.15.0`) |
| **Model SDK** | Google Gen AI SDK (`google-genai >= 2.30.1`) |
| **Gemini Models** | `gemini-3.8-flash` (default), `gemini-3.5-flash-lite` (fast/low-cost), `gemini-4-argon` (optional deep reasoning), `gemini-3.8-live` (real-time voice) |
| **Structured Schemas** | Pydantic v2 (`output_schema`) |
| **Web UI & API** | Streamlit (dark developer dashboard) + FastAPI + Uvicorn |
| **Memory** | ADK `InMemorySessionService` + SQLite (WAL mode) |
| **Testing** | Pytest + `pytest-asyncio` + FastAPI `TestClient` |

---

## Repository Structure

```text
multimodal-ai-agents/
├── README.md
├── LICENSE
├── .gitignore
├── .dockerignore
├── Dockerfile
├── .env.example
├── requirements.txt
├── pyproject.toml
├── core/                        # Config, Pydantic schemas, cost tracker, safety, logging
├── agents/
│   ├── root_agent.py            # Dynamic ADK multi-agent coordinator + ToolContext tools
│   ├── runner_utils.py          # Shared ADK Runner engine, caching, retries, telemetry
│   ├── vision_agent/            # Eyes: screenshot & diagram analysis
│   ├── audio_agent/             # Ears: prerecorded audio + live_voice.py (Gemini Live)
│   ├── document_agent/          # PDF & config document specialist
│   ├── reasoning_agent/         # Brain: cross-modal root-cause synthesis
│   └── lab_assistant/           # Capstone 3-stage ADK SequentialAgent
├── tools/                       # Image, audio, PDF, KB search, read-only diagnostics
├── memory/                      # Short-term session context + SQLite persistence
├── evaluation/                  # Offline subsystem checks + live Gemini rubric benchmark
├── app/
│   ├── streamlit_app.py         # 7-section interactive Streamlit application
│   ├── components/              # Dark theme styles, trace bars, report cards, sidebar
│   └── api.py                   # FastAPI REST backend
├── examples/                    # 01 through 07 progressive workshop scripts
├── sample_data/                 # Generator + synthetic PNG screenshots, WAVs, PDF, configs
├── tests/                       # Unit & integration tests for agents, tools, memory, API
└── docs/                        # Architecture, setup, curriculum, safety, and deployment
```

---

## Prerequisites & Installation

1. **Python 3.11+** and **Git** installed.
2. Clone the repository and install dependencies inside a virtual environment:

```bash
git clone https://github.com/bhakareashutosh/multimodal-ai-agents.git
cd multimodal-ai-agents

# Windows PowerShell:
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# macOS / Linux:
# python3 -m venv .venv && source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

---

## Gemini API Key Setup

1. Create an API key in [Google AI Studio](https://aistudio.google.com/apikey).
   - **Free Tier Note**: A free Google AI Studio key works for running the examples and interactive Streamlit playgrounds (`gemini-3.8-flash` and `gemini-3.5-flash-lite`). Paid billing is only needed if you require higher RPM quotas for rapid batch evaluations or high-volume `gemini-4-argon` usage.
2. Copy `.env.example` to `.env` and paste your key:

```bash
cp .env.example .env
# Edit .env -> GEMINI_API_KEY=your_real_api_key
```

---

## Learning Path & Running Workshop Examples

Follow [docs/workshop-guide.md](docs/workshop-guide.md) and run the progressive examples in order:

```bash
# 0. Generate/refresh synthetic screenshots, spoken WAVs, PDF runbook, and configs
python sample_data/generate_samples.py

# 1. Build your first Google ADK text agent with session memory
python examples/01_text_agent.py

# 2. Give an agent Eyes — structured screenshot error analysis
python examples/02_vision_agent.py

# 3. Give an agent Ears — prerecorded WAV analysis (add --live for Gemini Live WebSocket)
python examples/03_audio_agent.py

# 4. Read PDF runbooks & audit Nginx configuration files with citations
python examples/04_document_agent.py

# 5. Connect read-only diagnostic tools, approval gates & SQLite preferences
python examples/05_tool_using_agent.py

# 6. Coordinate specialized ADK sub-agents via the Root Agent
python examples/06_multi_agent_system.py

# 7. Run the Capstone 3-stage AI DevOps Lab Assistant pipeline
python examples/07_lab_assistant.py
```

---

## Launching the Streamlit Dashboard & FastAPI Server

### Interactive Streamlit Application

```bash
streamlit run app/streamlit_app.py
```

Explore all seven interactive workspaces at `http://localhost:8501`:
1. **Dashboard** — Architecture overview, active model tiers, and offline subsystem self-check.
2. **Vision Playground** — Upload images or inspect built-in terminal/architecture screenshots.
3. **Audio Playground** — Transcribe and answer spoken technical questions from audio files.
4. **Document Playground** — Query PDF runbooks and configuration files with supporting citations.
5. **Multi-Agent Playground** — Observe ADK agent delegation and tool execution traces live.
6. **AI Lab Assistant** — Diagnose Linux, Docker, Kubernetes, and OpenShift lab screenshots with copyable read-only commands.
7. **Voice Playground** — Stream microphone audio or text over WebSockets to `gemini-3.8-live`.

### FastAPI Backend

```bash
uvicorn app.api:app --host 127.0.0.1 --port 8000 --reload
```

---

## Screenshots & Sample Visual Assets

Sample input screenshots are pre-generated in `sample_data/screenshots/`:
- `sample_data/screenshots/01_k8s_imagepullbackoff.png` — Kubernetes `ImagePullBackOff` / `manifest unknown` terminal capture
- `sample_data/screenshots/02_k8s_crashloopbackoff.png` — Kubernetes `CrashLoopBackOff` / `OOMKilled (Exit Code 137)` capture
- `sample_data/screenshots/06_microservices_architecture.png` — Cloud-native service architecture & health diagram

> **UI Screenshot Placeholders (for forks/instructors publishing workshop slides):**
> - `[Placeholder: docs/images/dashboard-overview.png — Capture Streamlit Dashboard tab at 1440x900]`
> - `[Placeholder: docs/images/lab-assistant-diagnosis.png — Capture AI Lab Assistant diagnosing 01_k8s_imagepullbackoff.png]`
> - `[Placeholder: docs/images/voice-playground-live.png — Capture Gemini Live Voice Playground turn]`

---

## Supported DevOps Use Cases

The AI Lab Assistant and troubleshooting knowledge base cover:
1. Kubernetes / OpenShift `ImagePullBackOff` & `ErrImagePull`
2. Kubernetes / OpenShift `CrashLoopBackOff` (`OOMKilled` exit code 137 & startup crashes)
3. Kubernetes Pod `FailedScheduling` (insufficient CPU/memory, node taints, unbound PVCs)
4. Docker daemon connectivity (`Cannot connect to the Docker daemon at unix:///var/run/docker.sock`)
5. Linux & container `Permission denied` (`chmod`, socket groups, OpenShift arbitrary UIDs)
6. Linux disk full (`No space left on device` / `ENOSPC` & inode exhaustion `df -i`)
7. Failed `systemd` units (`Active: failed`, `status=203/EXEC`, `journalctl -xeu`)
8. Nginx configuration errors (`nginx: [emerg] unexpected "}"`, missing semicolons, upstream 502s)

---

## Cost Optimization & Safety Considerations

- **No Arbitrary Command Execution**: Tools never execute shell commands on the host; state-changing fixes require explicit confirmation via `HumanApprovalGate`.
- **Upload & Secret Protection**: Binary magic-byte validation blocks spoofed files; `SecretRedactingFilter` scrubs API keys from logs; raw uploads are excluded from SQLite persistence by default.
- **Cost Controls**: Images are resized (`MAX_IMAGE_DIMENSION=1280`), duplicate requests hit `ResponseCache`, agent loops stop at `MAX_AGENT_STEPS=8`, and live token/USD estimates appear in the sidebar.
- Read full details in [docs/agent-safety.md](docs/agent-safety.md).

---

## Testing & Evaluation

```bash
# Run full unit & integration test suite (works offline; runs live Gemini tests if GEMINI_API_KEY is set)
pytest -v
```

---

## Deployment

- **Local**: `streamlit run app/streamlit_app.py`
- **Docker**: `docker build -t multimodal-ai-agents . && docker run -p 8080:8080 --env-file .env multimodal-ai-agents`
- **Google Cloud Run**: Managed serverless deployment with Secret Manager — see [docs/deployment.md](docs/deployment.md).

---

## Troubleshooting

- **`GEMINI_API_KEY is not configured`**: Copy `.env.example` to `.env` and set a valid key, or paste a session key in the Streamlit sidebar.
- **`429 RESOURCE_EXHAUSTED` / Quota Exceeded**: Wait 30–60 seconds for free-tier RPM reset or set `GEMINI_DEFAULT_MODEL=gemini-3.5-flash-lite` in `.env`.
- **Microphone not detected in Voice Playground**: Browser microphone access requires `http://localhost` or `https://`. You can also test the Live WebSocket using the live text input field on the same page.

---

## Contributing

Contributions adding new workshop labs, DevOps scenarios, or ADK evaluation cases are welcome!
1. Fork the repository and create a feature branch.
2. Add unit tests in `tests/` and verify `pytest` passes without hardcoded keys.
3. Submit a pull request describing the educational value for workshop participants.
