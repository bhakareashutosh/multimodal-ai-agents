# Agent Safety, Security & Limitations

Building AI agents that diagnose infrastructure errors requires strict engineering guardrails. This document details the controls implemented in this repository and the known limitations of a workshop demo environment.

---

## Implemented Security & Safety Controls

### 1. Zero Host Shell Execution
- **Policy**: No agent or tool in this repository calls `subprocess.run(..., shell=True)` or executes generated commands on the host machine.
- **Implementation**: `tools/diagnostic_tools.py` strictly returns **read-only inspection commands** for the student to review and copy manually, or returns deterministic sandboxed outputs (`simulated=True`).

### 2. Command Risk Classification & Human Approval Gate (`core/safety.py`)
- Every CLI command emitted in `LabTroubleshootingReport` passes through `classify_command_safety()`:
  - `safe_readonly`: Read-only inspection commands (`kubectl describe`, `df -hT`, `nginx -t`, `systemctl status`).
  - `mutating_requires_approval`: State-changing commands (`kubectl rollout restart`, `systemctl restart`, `docker start`).
  - `destructive_blocked`: High-risk operations (`rm -rf`, `mkfs`, `dd if=`, `kubectl delete`, `docker system prune`, `chmod 777`).
- Any mutating or destructive remediation automatically flags `requires_human_approval=True` and creates a pending ticket in `HumanApprovalGate`.

### 3. Strict File Upload Validation (`validate_upload`)
- Enforces per-modality size limits (`MAX_IMAGE_UPLOAD_MB`, `MAX_AUDIO_UPLOAD_MB`, `MAX_DOCUMENT_UPLOAD_MB`).
- Sanitizes filenames (`sanitize_filename`) to strip directory traversal sequences (`../`, `..\\`).
- Verifies **binary magic-byte signatures** (PNG, JPEG, GIF, WEBP, PDF `%PDF-`, RIFF/WAVE, OGG, FLAC, MP3 headers, and UTF-8 null-byte checks) so renamed executables or corrupted binaries are rejected before touching downstream parsers.

### 4. Secret Redaction & Privacy-First Memory
- API keys are loaded strictly from environment variables (`core/config.py`).
- `SecretRedactingFilter` (`core/logging_utils.py`) scrubs `AIza...` keys and `Authorization`/`api_key` patterns from all Python log records.
- Long-term SQLite memory (`memory/memory_manager.py`) stores only redacted text summaries—never raw uploaded screenshots, voice clips, or PDFs (`STORE_RAW_UPLOADS=false`).

### 5. Runaway Loop & Cost Protection
- ADK `RunConfig(max_llm_calls=MAX_AGENT_STEPS)` caps the maximum LLM/tool turns per request.
- Large screenshots are downscaled to `MAX_IMAGE_DIMENSION` before API transmission.

---

## Known Security Limitations of This Workshop Demo

Before adapting this repository for multi-tenant production use, address the following demo boundaries:

1. **Authentication & Multi-Tenancy**: Streamlit and FastAPI endpoints use a client-supplied `user_id` string for workshop simplicity and do not include OAuth2/OIDC authentication or per-user RBAC.
2. **Prompt Injection inside Untrusted Screenshots/Documents**: Terminal screenshots or PDFs from untrusted third parties could contain visual/textual prompt-injection instructions. Because host shell execution is disabled and commands are deterministically scanned by `classify_command_safety()`, injected text cannot execute code on the server, but humans must always read suggested CLI commands before pasting them into a real terminal.
3. **Browser Live API Credentials**: The Streamlit Voice Playground connects to Gemini Live from the Python backend so `GEMINI_API_KEY` stays server-side. If you build a direct browser-to-Gemini WebSocket/WebRTC frontend, **never** ship a long-lived `GEMINI_API_KEY` to client JavaScript—mint short-lived **ephemeral tokens** on your backend instead.
4. **Local SQLite Concurrency**: SQLite in WAL mode is ideal for local single-instance workshops; use Cloud SQL (PostgreSQL) with ADK's `DatabaseSessionService` for horizontally scaled multi-instance deployments.
