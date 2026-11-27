"""Centralized environment configuration for Multimodal AI Agents Workshop."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)

logger = logging.getLogger(__name__)

DEPRECATED_MODEL_PREFIXES = ("gemini-1.5", "gemini-2.0", "gemini-2.5", "gemini-3.1-flash-live")


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _sanitize_model_name(model_name: str, fallback: str = "gemini-3.8-flash") -> str:
    cleaned = (model_name or "").strip()
    if not cleaned:
        return fallback
    if any(cleaned.startswith(prefix) for prefix in DEPRECATED_MODEL_PREFIXES):
        logger.warning(
            "Deprecated Gemini model '%s' configured; automatically substituting '%s'.",
            cleaned,
            fallback,
        )
        return fallback
    return cleaned


@dataclass
class Settings:
    """Application settings loaded strictly from environment variables."""

    gemini_api_key: str = field(default="")
    default_model: str = field(default="gemini-3.8-flash")
    lite_model: str = field(default="gemini-3.5-flash-lite")
    reasoning_model: str = field(default="gemini-3.8-flash")
    live_model: str = field(default="gemini-3.8-live")
    transcribe_model: str = field(default="gemini-3.5-transcribe")

    max_image_dimension: int = field(default=1280)
    enable_response_cache: bool = field(default=True)
    max_agent_steps: int = field(default=8)
    api_max_retries: int = field(default=3)
    api_retry_base_delay: float = field(default=1.5)

    max_image_upload_mb: float = field(default=10.0)
    max_audio_upload_mb: float = field(default=15.0)
    max_document_upload_mb: float = field(default=20.0)
    require_human_approval: bool = field(default=True)
    store_raw_uploads: bool = field(default=False)

    memory_db_path: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "workshop_memory.db")
    log_level: str = field(default="INFO")
    api_host: str = field(default="127.0.0.1")
    api_port: int = field(default=8000)
    streamlit_port: int = field(default=8501)

    @classmethod
    def from_env(cls) -> "Settings":
        raw_key = (
            os.getenv("GEMINI_API_KEY")
            or os.getenv("GOOGLE_API_KEY")
            or ""
        ).strip()
        placeholder_values = {"", "your_gemini_api_key_here", "YOUR_API_KEY", "changeme"}
        api_key = "" if raw_key in placeholder_values else raw_key

        # Ensure both Google GenAI SDK and Google ADK see the configured key
        if api_key:
            os.environ.setdefault("GEMINI_API_KEY", api_key)
            os.environ.setdefault("GOOGLE_API_KEY", api_key)

        db_raw = os.getenv("MEMORY_DB_PATH", "data/workshop_memory.db").strip()
        db_path = Path(db_raw)
        if not db_path.is_absolute():
            db_path = PROJECT_ROOT / db_path

        return cls(
            gemini_api_key=api_key,
            default_model=_sanitize_model_name(
                os.getenv("GEMINI_DEFAULT_MODEL", "gemini-3.8-flash"),
                fallback="gemini-3.8-flash",
            ),
            lite_model=_sanitize_model_name(
                os.getenv("GEMINI_LITE_MODEL", "gemini-3.5-flash-lite"),
                fallback="gemini-3.5-flash-lite",
            ),
            reasoning_model=_sanitize_model_name(
                os.getenv("GEMINI_REASONING_MODEL", "gemini-3.8-flash"),
                fallback="gemini-3.8-flash",
            ),
            live_model=_sanitize_model_name(
                os.getenv("GEMINI_LIVE_MODEL", "gemini-3.8-live"),
                fallback="gemini-3.8-live",
            ),
            transcribe_model=_sanitize_model_name(
                os.getenv("GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe"),
                fallback="gemini-3.5-transcribe",
            ),
            max_image_dimension=int(os.getenv("MAX_IMAGE_DIMENSION", "1280")),
            enable_response_cache=_parse_bool(os.getenv("ENABLE_RESPONSE_CACHE"), True),
            max_agent_steps=max(1, int(os.getenv("MAX_AGENT_STEPS", "8"))),
            api_max_retries=max(0, int(os.getenv("API_MAX_RETRIES", "3"))),
            api_retry_base_delay=max(0.2, float(os.getenv("API_RETRY_BASE_DELAY", "1.5"))),
            max_image_upload_mb=float(os.getenv("MAX_IMAGE_UPLOAD_MB", "10")),
            max_audio_upload_mb=float(os.getenv("MAX_AUDIO_UPLOAD_MB", "15")),
            max_document_upload_mb=float(os.getenv("MAX_DOCUMENT_UPLOAD_MB", "20")),
            require_human_approval=_parse_bool(os.getenv("REQUIRE_HUMAN_APPROVAL"), True),
            store_raw_uploads=_parse_bool(os.getenv("STORE_RAW_UPLOADS"), False),
            memory_db_path=db_path,
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
            api_host=os.getenv("API_HOST", "127.0.0.1"),
            api_port=int(os.getenv("API_PORT", "8000")),
            streamlit_port=int(os.getenv("PORT", "8501")),
        )

    @property
    def has_api_key(self) -> bool:
        return bool(self.gemini_api_key)

    def require_api_key(self) -> str:
        """Return API key or raise a clear, actionable setup error."""
        if not self.has_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured. Copy `.env.example` to `.env` and set "
                "GEMINI_API_KEY=<your-key> from https://aistudio.google.com/apikey."
            )
        return self.gemini_api_key


def get_settings() -> Settings:
    """Reload-friendly accessor for current application settings."""
    return Settings.from_env()
