<div align="center">

<img src="docs/assets/hero-banner.svg" alt="Building Agents with Eyes and Ears — 3D Animated Banner" width="100%" />

<br/>

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Google Gemini](https://img.shields.io/badge/Google_Gemini-3.8_Flash_%26_Live-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white)](https://aistudio.google.com/)
[![Google ADK](https://img.shields.io/badge/Google_ADK-Multi--Agent-34A853?style=for-the-badge&logo=google&logoColor=white)](https://google.github.io/adk-docs/)
[![Streamlit UI](https://img.shields.io/badge/Streamlit-Dark_Dashboard-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B?style=for-the-badge)](LICENSE)

<h3>🚀 A Beginner-Friendly Workshop to Build AI Agents That Can <b>See</b>, <b>Hear</b>, <b>Think</b>, and <b>Act Safely</b></h3>

<p>
  <a href="#-quick-start-in-3-minutes"><b>⚡ Quick Start</b></a> •
  <a href="#-the-4-superpowers"><b>✨ 4 Superpowers</b></a> •
  <a href="#-step-by-step-learning-path"><b>🎓 Workshop Path</b></a> •
  <a href="#-interactive-web-app"><b>🖥️ Web Dashboard</b></a> •
  <a href="#-deploy-anywhere"><b>☁️ Deploy</b></a>
</p>

</div>

<img src="docs/assets/section-divider.svg" width="100%" alt="" />

## 👋 What Is This Project? (In Plain English)

Most AI tutorials only show you how to build a **text chatbot**.  
Real life is messier! When something breaks on your computer or cloud server, you usually have:

- 🖼️ **A screenshot** of a scary red terminal error
- 🎙️ **A voice message** or live spoken question explaining what happened
- 📄 **A PDF manual or config file** with rules and settings

This project teaches you how to connect **Google Gemini** and **Google Agent Development Kit (ADK)** so a team of small, focused AI agents can work together—just like real teammates—to **look at your screenshot, listen to your voice, check your docs, remember past fixes, and give you a clear, safe solution.**

> [!TIP]
> **Built for Beginners & Builders:** Every example in `examples/` is short, well-commented, and explains *what* you are building, *why* it matters, and *how* to run it. No prior multi-agent experience needed!

<br/>

## ✨ The 4 Superpowers

<p align="center">
  <img src="docs/assets/four-superpowers.svg" alt="The 4 Superpowers of Multimodal Agents" width="100%" />
</p>

| Superpower | Agent Name | What It Does Simply |
| :--- | :--- | :--- |
| 👁️ **Eyes** | **Vision Agent** | Looks at screenshots, terminal errors, UI screens, and architecture diagrams and pulls out the exact problem. |
| 🎙️ **Ears + Voice** | **Audio & Live Agent** | Understands uploaded `.wav`/`.mp3` recordings **and** talks with you in real time over **Gemini Live** WebSockets. |
| 📄 **Reader + Memory** | **Document Agent + SQLite** | Reads PDF runbooks and config files with page/line numbers, and remembers your past fixes for next time. |
| 🧠 **Brain + Safety** | **Reasoning & Lab Assistant** | Connects all the clues, explains the issue in plain beginner language, and **never** runs dangerous commands on your PC. |

<img src="docs/assets/section-divider.svg" width="100%" alt="" />

## 🔄 How the Agents Work Together

Here is how our flagship **AI DevOps Lab Assistant** diagnoses a broken Linux, Docker, Kubernetes, or OpenShift lab from a single screenshot:

<p align="center">
  <img src="docs/assets/agent-flow-animated.svg" alt="Animated Flow of the AI Lab Assistant" width="100%" />
</p>

```mermaid
flowchart LR
    U["🧑‍💻 You\n(Text / Image / Voice / PDF)"] --> R["🧭 Root Coordinator\n(Google ADK)"]
    R --> V["👁️ Vision Agent\n(Eyes)"]
    R --> A["🎙️ Audio Agent\n(Ears)"]
    R --> D["📄 Document Agent\n(PDF & Configs)"]
    R --> B["🧠 Reasoning Agent\n(Brain)"]
    V & A & D & B --> T["🛠️ Safe Read-Only Tools\n+ SQLite Memory"]
    T --> G["✅ Clear Answer\n+ Copyable Commands"]
```

<img src="docs/assets/section-divider.svg" width="100%" alt="" />

## 👀 Real Visual Examples Included Out of the Box

You don't even need to hunt for test files! This repo comes pre-loaded with realistic error screenshots, spoken English audio clips, a PDF runbook, and broken config files inside [`sample_data/`](sample_data/).

<table>
  <tr>
    <td width="50%" align="center">
      <b>📸 Sample Terminal Error Screenshot</b><br/>
      <sub><code>sample_data/screenshots/01_k8s_imagepullbackoff.png</code></sub><br/><br/>
      <img src="sample_data/screenshots/01_k8s_imagepullbackoff.png" alt="Sample Kubernetes ImagePullBackOff Screenshot" width="96%" />
    </td>
    <td width="50%" align="center">
      <b>🗺️ Sample Cloud Architecture Diagram</b><br/>
      <sub><code>sample_data/screenshots/06_microservices_architecture.png</code></sub><br/><br/>
      <img src="sample_data/screenshots/06_microservices_architecture.png" alt="Sample Microservices Architecture Diagram" width="96%" />
    </td>
  </tr>
</table>

> **UI Screenshot Slots (for instructors customizing slides):**
> - `[Placeholder: docs/images/dashboard-overview.png — Capture Streamlit Dashboard tab]`
> - `[Placeholder: docs/images/lab-assistant-diagnosis.png — Capture AI Lab Assistant diagnosis report]`

<img src="docs/assets/section-divider.svg" width="100%" alt="" />

## ⚡ Quick Start in 3 Minutes

### 1️⃣ What You Need
- **Python 3.11+** installed on your computer
- **Git** installed
- A **Google Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey) *(a free-tier key works great for learning and running the examples!)*

### 2️⃣ Clone & Install

```bash
git clone https://github.com/bhakareashutosh/multimodal-ai-agents.git
cd multimodal-ai-agents

# Create and activate a virtual environment
# On Windows (PowerShell):
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# On macOS / Linux:
# python3 -m venv .venv && source .venv/bin/activate

# Install packages
pip install --upgrade pip
pip install -r requirements.txt
```

### 3️⃣ Add Your Gemini API Key

Copy the example config file to `.env`:

```bash
cp .env.example .env
```

Open `.env` and paste your key on the first line:

```ini
GEMINI_API_KEY=your_real_api_key_here
```

> [!IMPORTANT]
> Your `.env` file is protected by `.gitignore` so your secret API key will **never** be uploaded to GitHub.

<img src="docs/assets/section-divider.svg" width="100%" alt="" />

## 🎓 Step-by-Step Learning Path

Run these 7 bite-sized scripts in order to learn multimodal agents from scratch. Full lesson notes are in **[docs/workshop-guide.md](docs/workshop-guide.md)**!

| Step | Run This Command | What You Will Learn |
| :---: | :--- | :--- |
| **01** | `python examples/01_text_agent.py` | 🌱 Build your very first Google ADK agent that remembers chat history. |
| **02** | `python examples/02_vision_agent.py` | 👁️ Give your agent **Eyes** to read a Kubernetes error screenshot into clean JSON. |
| **03** | `python examples/03_audio_agent.py` | 🎙️ Give your agent **Ears** to transcribe & answer a spoken `.wav` question *(add `--live` for real-time voice!)*. |
| **04** | `python examples/04_document_agent.py` | 📄 Teach your agent to read PDFs and spot bugs in an Nginx config file with line numbers. |
| **05** | `python examples/05_tool_using_agent.py` | 🛠️ Connect safe lookup tools, user preferences, and a Human Approval Gate. |
| **06** | `python examples/06_multi_agent_system.py` | 🤝 Watch a **Root Agent** route tasks to Vision, Audio, Document, and Reasoning teammates. |
| **07** | `python examples/07_lab_assistant.py` | 🏆 **Capstone:** Run the 3-stage **AI DevOps Lab Assistant** end-to-end! |

<img src="docs/assets/section-divider.svg" width="100%" alt="" />

## 🖥️ Interactive Web App & API

Launch the modern dark-mode **Streamlit Dashboard** with one command:

```bash
streamlit run app/streamlit_app.py
```

Then open **`http://localhost:8501`** in your browser to try all **7 interactive playgrounds**:

1. 🏠 **Dashboard** — Visual architecture overview, model settings, and 1-click offline health check.
2. 👁️ **Vision Playground** — Upload any screenshot or pick a sample error image and get instant structured answers.
3. 🎧 **Audio Playground** — Upload voice recordings, read the transcript, and see extracted technical clues.
4. 📚 **Document Playground** — Ask questions about PDFs or config files and get exact page/line citations.
5. 🧩 **Multi-Agent Playground** — Send any request and watch which specialist agents and tools jump in to help.
6. 🧑‍🔬 **AI Lab Assistant** — Pick **Linux**, **Docker**, **Kubernetes**, or **OpenShift**, upload a broken lab screenshot, and get a friendly step-by-step fix guide with copyable terminal commands.
7. 🗣️ **Voice Playground (Gemini Live)** — Speak into your mic and hear Gemini talk back with 24kHz voice over live WebSockets!

*(Want a REST API too? Run `uvicorn app.api:app --port 8000 --reload` and visit `http://127.0.0.1:8000/docs`!)*

<br/>

## 🩺 Real Problems the AI Lab Assistant Can Diagnose

- 🐳 **Docker Daemon Errors** — *"Cannot connect to the Docker daemon at unix:///var/run/docker.sock"*
- 📦 **ImagePullBackOff & ErrImagePull** — Bad image tags or missing registry pull secrets
- 💥 **CrashLoopBackOff** — Apps crashing on startup or running out of RAM (`OOMKilled` / Exit Code `137`)
- ⏳ **Kubernetes Scheduling Errors** — Pods stuck `Pending` due to CPU/RAM limits, taints, or PVCs
- 🔒 **Permission Denied** — Linux file permissions, SSH keys, Docker groups, and OpenShift UIDs
- 💾 **Linux Disk Full** — `No space left on device` (`ENOSPC`) and 100% inode exhaustion
- ⚙️ **Failed Systemd Services** — `Active: failed` and `status=203/EXEC` startup bugs
- 🌐 **Nginx Config Errors** — `nginx: [emerg]` missing semicolons and `502 Bad Gateway` port mismatches

<img src="docs/assets/section-divider.svg" width="100%" alt="" />

## 🛡️ Safe by Design & Easy on Your Wallet

We built real-world guardrails right into the code so you can experiment with confidence:

- 🚫 **Zero Auto-Execution:** The AI **never** runs shell commands on your machine. It gives you safe, read-only checkup commands (`kubectl describe`, `df -h`, `nginx -t`) that *you* choose when to copy and run.
- ✋ **Human Approval Gate:** Any fix that changes a server or restarts a service is clearly badged as `REQUIRES HUMAN APPROVAL`.
- 🔐 **File & Key Protection:** Uploaded files are checked by size and binary header bytes (blocking fake/spoofed files), raw uploads aren't saved to the database by default, and API keys are automatically scrubbed from logs.
- 💰 **Smart Cost Saving:** Large screenshots are shrunk automatically to save tokens, repeat requests use a fast local cache, agent loops stop at `MAX_AGENT_STEPS=8`, and live token cost (`$0.000...`) is shown right in the sidebar!

Read the full safety breakdown in **[docs/agent-safety.md](docs/agent-safety.md)**.

<br/>

## 🛠️ Tech Stack

| Part | What We Used |
| :--- | :--- |
| **AI Models** | `gemini-3.8-flash` (main), `gemini-3.5-flash-lite` (fast & cheap), `gemini-3.8-live` (real-time voice), optional `gemini-4-argon` |
| **Agent Framework** | **Google Agent Development Kit (`google-adk`)** + **Google Gen AI SDK (`google-genai`)** |
| **Structured Data** | **Pydantic v2** (guarantees clean JSON outputs every time) |
| **Web UI & API** | **Streamlit** + **FastAPI** + **Uvicorn** |
| **Memory** | ADK Session Memory (short-term) + **SQLite** (long-term preferences & past lab fixes) |
| **Testing** | **Pytest** (`pytest -v` runs 20+ automated checks in ~3 seconds) |

<br/>

<details>
<summary><b>📂 Click to View Full Folder Structure</b></summary>

```text
multimodal-ai-agents/
├── README.md                    # You are here!
├── .env.example                 # Template for your API key & settings
├── Dockerfile                   # Ready for Docker & Google Cloud Run
├── requirements.txt             # Python dependencies
├── core/                        # Settings, Pydantic schemas, cost tracker & safety rules
├── agents/
│   ├── root_agent.py            # Coordinator that routes work to specialist agents
│   ├── vision_agent/            # 👁️ Eyes: analyzes screenshots & diagrams
│   ├── audio_agent/             # 🎙️ Ears: audio files + live_voice.py (Gemini Live)
│   ├── document_agent/          # 📄 Reads PDFs, logs & config files
│   ├── reasoning_agent/         # 🧠 Connects clues to find root causes
│   └── lab_assistant/           # 🧑‍🔬 3-stage ADK Workflow for DevOps lab debugging
├── tools/                       # Safe read-only diagnostic & knowledge-base tools
├── memory/                      # Short-term chat memory + SQLite database
├── evaluation/                  # Accuracy, safety & cost evaluation scripts
├── app/                         # Streamlit web app + FastAPI backend
├── examples/                    # 01 to 07 beginner-friendly step-by-step scripts
├── sample_data/                 # Pre-built screenshots, spoken WAVs, PDF & configs
├── tests/                       # Automated Pytest unit & API tests
└── docs/                        # Deep-dive guides + animated 3D SVG assets
```

</details>

<details>
<summary><b>☁️ Click to View Deployment Options (Local, Docker & Google Cloud Run)</b></summary>

### Option A: Run Locally
```bash
streamlit run app/streamlit_app.py
```

### Option B: Run with Docker
```bash
docker build -t multimodal-ai-agents .
docker run --rm -p 8080:8080 --env-file .env multimodal-ai-agents
```
Then open `http://localhost:8080`.

### Option C: Deploy to Google Cloud Run
```bash
gcloud run deploy multimodal-ai-workshop \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 1Gi \
  --set-secrets "GEMINI_API_KEY=gemini-api-key:latest"
```
See full step-by-step cloud instructions in **[docs/deployment.md](docs/deployment.md)**.

</details>

<details>
<summary><b>🔧 Click for Quick Troubleshooting</b></summary>

- **"GEMINI_API_KEY is not configured"** → Make sure you copied `.env.example` to `.env` and replaced `your_gemini_api_key_here` with your real key (or paste your key directly into the left sidebar in Streamlit!).
- **"Quota or rate limit exceeded (429)"** → Free keys allow a limited number of requests per minute. Wait ~30 seconds, or switch the sidebar model dropdown to `gemini-3.5-flash-lite`.
- **Mic not showing in Voice Playground** → Browsers only allow mic access on `http://localhost` or `https://`. You can also test the live voice response using the text box right underneath the mic!
- **Want to verify everything works offline?** → Run `pytest -v` in your terminal.

</details>

<img src="docs/assets/section-divider.svg" width="100%" alt="" />

## 🤝 Contributing

Want to add a new lab scenario, tool, or language translation for students?
1. Fork this repo and create a new branch.
2. Add tests in `tests/` and make sure `pytest -v` passes (never hardcode API keys!).
3. Open a Pull Request—we'd love to review it!

---

<div align="center">
  <sub>Built with ❤️ using <b>Google Gemini</b> &amp; <b>Google Agent Development Kit (ADK)</b> • Licensed under <a href="LICENSE">MIT</a></sub>
</div>
