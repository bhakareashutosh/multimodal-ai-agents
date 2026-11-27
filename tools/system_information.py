"""Safe, non-sensitive runtime status tool for observability and workshop diagnostics."""

from __future__ import annotations

import platform
import sys
from typing import Any

from core.config import get_settings
from core.cost_tracker import GLOBAL_COST_TRACKER


def get_workshop_runtime_info() -> dict[str, Any]:
    """Return non-sensitive runtime configuration, model tiers, upload limits, and cost metrics.

    Never exposes API keys, environment variables, host network addresses, or user paths.

    Returns:
        Dictionary of sanitized runtime configuration and telemetry counters.
    """
    settings = get_settings()
    cost_summary = GLOBAL_COST_TRACKER.summary()
    return {
        "python_version": sys.version.split()[0],
        "os_family": platform.system(),
        "api_key_configured": settings.has_api_key,
        "models": {
            "default_multimodal": settings.default_model,
            "lite_fast": settings.lite_model,
            "deep_reasoning": settings.reasoning_model,
            "live_voice": settings.live_model,
            "transcribe": settings.transcribe_model,
        },
        "guardrails": {
            "max_image_upload_mb": settings.max_image_upload_mb,
            "max_audio_upload_mb": settings.max_audio_upload_mb,
            "max_document_upload_mb": settings.max_document_upload_mb,
            "max_agent_steps": settings.max_agent_steps,
            "require_human_approval": settings.require_human_approval,
            "host_shell_execution": "disabled",
        },
        "session_telemetry": {
            "total_requests": cost_summary["total_requests"],
            "cache_hits": cost_summary["cache_hits"],
            "total_input_tokens": cost_summary["total_input_tokens"],
            "total_output_tokens": cost_summary["total_output_tokens"],
            "total_estimated_cost_usd": cost_summary["total_estimated_cost_usd"],
        },
    }
