"""Unit tests for image, audio, document, KB search, safety guardrails, and diagnostic tools."""

from __future__ import annotations

import io
from PIL import Image
import pytest

from core.config import PROJECT_ROOT
from core.safety import ValidationError, classify_command_safety, sanitize_filename, validate_upload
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
from tools.document_reader import extract_document_content, read_local_reference_document
from tools.image_analysis import inspect_image_metadata, preprocess_image_bytes
from tools.knowledge_search import search_troubleshooting_kb
from tools.system_information import get_workshop_runtime_info


def test_image_downscaling_and_metadata() -> None:
    buf = io.BytesIO()
    Image.new("RGB", (2400, 1600), color=(20, 40, 80)).save(buf, format="PNG")
    raw_bytes = buf.getvalue()

    opt_bytes, mime, meta = preprocess_image_bytes(raw_bytes, "huge_capture.png", max_dimension=1024)
    assert mime == "image/png"
    assert meta["resized_for_cost_optimization"] is True
    assert meta["processed_dimensions"] == "1024x683"
    assert len(opt_bytes) > 0


def test_spoofed_magic_bytes_rejected() -> None:
    fake_png = b"MZ\x90\x00not_a_real_png_header"
    with pytest.raises(ValidationError, match="PNG magic bytes"):
        validate_upload(fake_png, "spoofed.png", category="image")


def test_upload_size_limit_enforced() -> None:
    buf = io.BytesIO()
    Image.new("RGB", (200, 200), color=(100, 100, 100)).save(buf, format="PNG")
    with pytest.raises(ValidationError, match="exceeding limit"):
        validate_upload(buf.getvalue(), "tiny_limit.png", category="image", max_mb_override=0.0001)


def test_filename_sanitization_blocks_traversal() -> None:
    assert sanitize_filename("../../etc/passwd.txt") == "passwd.txt"


def test_audio_wav_preprocessing_and_pcm_roundtrip() -> None:
    wav_path = PROJECT_ROOT / "sample_data" / "audio" / "01_kubernetes_crashloop_question.wav"
    raw = wav_path.read_bytes()
    _, mime, meta = preprocess_audio_bytes(raw, wav_path.name)
    assert mime == "audio/wav"
    assert meta["duration_seconds"] > 0.5
    assert meta["estimated_audio_tokens"] >= 32

    pcm16 = convert_wav_to_pcm16_16khz(raw)
    assert len(pcm16) > 1000 and len(pcm16) % 2 == 0

    wrapped_wav = wrap_pcm24k_as_wav(pcm16, sample_rate=24000)
    assert wrapped_wav.startswith(b"RIFF")


def test_pdf_and_nginx_document_extraction() -> None:
    pdf_path = PROJECT_ROOT / "sample_data" / "documents" / "kubernetes_production_runbook.pdf"
    parsed_pdf = extract_document_content(pdf_path.read_bytes(), pdf_path.name)
    assert parsed_pdf["mime_type"] == "application/pdf"
    assert parsed_pdf["page_count"] >= 1
    assert "payment-api" in parsed_pdf["extracted_text"]

    conf_res = read_local_reference_document("nginx_reverse_proxy.conf")
    assert conf_res["status"] == "ok"
    assert "proxy_read_timeout 60s" in conf_res["extracted_text"]

    missing_res = read_local_reference_document("../secret.env")
    assert missing_res["status"] == "not_found"


def test_knowledge_search_covers_devops_scenarios() -> None:
    scenarios = [
        ("Error: ImagePullBackOff", "Kubernetes", "kb-k8s-imagepullbackoff"),
        ("OOMKilled CrashLoopBackOff", "Kubernetes", "kb-k8s-crashloopbackoff"),
        ("Insufficient cpu FailedScheduling", "Kubernetes", "kb-k8s-scheduling"),
        ("Cannot connect to the Docker daemon", "Docker", "kb-docker-daemon"),
        ("Permission denied", "Linux", "kb-linux-permission-denied"),
        ("No space left on device", "Linux", "kb-linux-disk-space"),
        ("status=203/EXEC Active: failed", "Linux", "kb-systemd-failed"),
        ("nginx: [emerg] unexpected }", "Linux", "kb-nginx-config"),
    ]
    for query, env, expected_id in scenarios:
        res = search_troubleshooting_kb(query, environment=env)
        assert res["match_count"] >= 1
        assert res["kb_matches"][0]["id"] == expected_id


def test_diagnostic_tools_and_command_safety_gate() -> None:
    openshift_cmds = suggest_diagnostic_commands("ImagePullBackOff", environment="OpenShift")
    assert openshift_cmds["host_execution"] == "disabled_by_safety_policy"
    assert all(c["command"].startswith("oc ") for c in openshift_cmds["commands"])
    assert all(c["read_only"] is True for c in openshift_cmds["commands"])

    sim = simulate_diagnostic_check("pod_events", target_name="payment-api", environment="Kubernetes")
    assert sim["simulated"] is True
    assert sim["host_executed"] is False
    assert "ImagePullBackOff" in sim["output"]

    assert classify_command_safety("rm -rf /var/log/*").risk_level == "destructive_blocked"
    approval = request_remediation_approval(
        "Restart Docker daemon",
        ["sudo systemctl start docker"],
    )
    assert approval["requires_human_approval"] is True
    assert approval["approval_ticket"]["status"] == "pending"


def test_sample_inspectors_and_runtime_info() -> None:
    img_info = inspect_image_metadata("01_k8s_imagepullbackoff.png")
    assert img_info["status"] == "ok"

    aud_info = inspect_audio_metadata("01_kubernetes_crashloop_question.wav")
    assert aud_info["status"] == "ok"

    runtime = get_workshop_runtime_info()
    assert runtime["guardrails"]["host_shell_execution"] == "disabled"
    assert "gemini_api_key" not in str(runtime).lower()
