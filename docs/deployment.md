# Deployment Guide

This project supports three deployment targets: **Local Development**, **Docker**, and **Google Cloud Run**.

---

## Option A: Local Development

1. Activate your Python 3.11+ virtual environment and install dependencies:
   ```bash
   pip install -r requirements.txt
   cp .env.example .env
   # Edit .env and set GEMINI_API_KEY
   ```
2. Launch the Streamlit interactive dashboard:
   ```bash
   streamlit run app/streamlit_app.py
   ```
3. *(Optional)* Run the FastAPI REST server alongside or independently:
   ```bash
   uvicorn app.api:app --host 127.0.0.1 --port 8000
   ```

---

## Option B: Docker Deployment

The included `Dockerfile` uses `python:3.11-slim`, runs as a non-root user (`appuser`), and excludes `.env`, `.venv`, and local `.db` files via `.dockerignore`.

### 1. Build the Image

```bash
docker build -t multimodal-ai-agents:latest .
```

### 2. Run the Container

Pass your local `.env` at runtime (never bake credentials into the image):

```bash
docker run --rm -p 8080:8080 --env-file .env multimodal-ai-agents:latest
```

Open `http://localhost:8080` in your browser.

*(Optional: To run the FastAPI backend container instead of Streamlit, override the command:)*

```bash
docker run --rm -p 8000:8000 --env-file .env multimodal-ai-agents:latest \
  uvicorn app.api:app --host 0.0.0.0 --port 8000
```

---

## Option C: Google Cloud Run

Google Cloud Run scales containers automatically to zero when idle and injects the `$PORT` environment variable (supported directly by `Dockerfile`).

### 1. Store Your Gemini API Key in Secret Manager

```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com secretmanager.googleapis.com

echo -n "YOUR_GEMINI_API_KEY" | gcloud secrets create gemini-api-key --data-file=-
```

### 2. Build & Deploy to Cloud Run

```bash
gcloud run deploy multimodal-ai-workshop \
  --source . \
  --region us-central1 \
  --platform managed \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1 \
  --timeout 300 \
  --set-env-vars "GEMINI_DEFAULT_MODEL=gemini-3.8-flash,GEMINI_LITE_MODEL=gemini-3.5-flash-lite,MEMORY_DB_PATH=/tmp/workshop_memory.db" \
  --set-secrets "GEMINI_API_KEY=gemini-api-key:latest"
```

### Cloud Run Notes
- **Stateless Storage**: Container instances write SQLite data to `/tmp/workshop_memory.db`, which persists for the lifetime of the container instance. For durable cross-instance persistence, connect ADK `DatabaseSessionService` to Cloud SQL for PostgreSQL.
- **Access Control**: Remove `--allow-unauthenticated` and enable Cloud IAM / Identity-Aware Proxy (IAP) if hosting an internal workshop with shared API quota.
