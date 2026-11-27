# Setup Guide

Follow these instructions to set up the workshop repository locally on **Windows**, **macOS**, or **Linux**.

---

## 1. Prerequisites

- **Python 3.11 or newer** (`python --version`)
- **Git** (`git --version`)
- **Google Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)
  - A free-tier Google AI Studio key works for running individual examples and interactive playground requests (`gemini-3.8-flash` / `gemini-3.5-flash-lite`).
  - Heavy batch evaluation or rapid multi-agent bursts benefit from a billing-enabled tier due to higher requests-per-minute (RPM) quotas.

---

## 2. Clone & Create a Virtual Environment

### Windows (PowerShell)

```powershell
git clone https://github.com/bhakareashutosh/multimodal-ai-agents.git
cd multimodal-ai-agents

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### macOS / Linux (Bash / Zsh)

```bash
git clone https://github.com/bhakareashutosh/multimodal-ai-agents.git
cd multimodal-ai-agents

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## 3. Configure Environment Variables

Copy `.env.example` to `.env` and add your API key:

```bash
cp .env.example .env
```

Edit `.env`:

```ini
GEMINI_API_KEY=AIzaSyYourRealKeyHere
GEMINI_DEFAULT_MODEL=gemini-3.8-flash
GEMINI_LITE_MODEL=gemini-3.5-flash-lite
GEMINI_REASONING_MODEL=gemini-3.8-flash
GEMINI_LIVE_MODEL=gemini-3.8-live
```

> **Security Tip:** `.env` is ignored by `.gitignore` and `.dockerignore`. Never commit API keys to Git.

---

## 4. Generate Multimodal Sample Assets & Verify Tests

Generate (or refresh) the synthetic terminal screenshots, spoken WAV audio clips, PDF runbook, and config files:

```bash
python sample_data/generate_samples.py
```

Run the automated test suite:

```bash
pytest
```

---

## 5. Run the Interactive Applications

### Streamlit Workshop Dashboard

```bash
streamlit run app/streamlit_app.py
```

Open `http://localhost:8501` in your browser.

### FastAPI REST Backend (Optional)

```bash
uvicorn app.api:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI Swagger docs are served at `http://127.0.0.1:8000/docs`.
