"""Reusable ADK-compatible tools for multimodal preprocessing, KB lookup, and safe diagnostics."""

from tools.audio_processing import (
    convert_wav_to_pcm16_16khz,
    inspect_audio_metadata,
    preprocess_audio_bytes,
    wrap_pcm24k_as_wav,
)
from tools.diagnostic_tools import (
    request_remediation_approval,
    simulate_diagnostic_check,
    suggest_diagnostic_commands,
)
from tools.document_reader import (
    extract_document_content,
    read_local_reference_document,
)
from tools.image_analysis import inspect_image_metadata, preprocess_image_bytes
from tools.knowledge_search import search_troubleshooting_kb
from tools.system_information import get_workshop_runtime_info

__all__ = [
    "preprocess_image_bytes",
    "inspect_image_metadata",
    "preprocess_audio_bytes",
    "inspect_audio_metadata",
    "convert_wav_to_pcm16_16khz",
    "wrap_pcm24k_as_wav",
    "extract_document_content",
    "read_local_reference_document",
    "search_troubleshooting_kb",
    "suggest_diagnostic_commands",
    "simulate_diagnostic_check",
    "request_remediation_approval",
    "get_workshop_runtime_info",
]
