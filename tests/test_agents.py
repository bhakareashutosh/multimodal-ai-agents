"""Tests for Google ADK agent hierarchies, sequential pipelines, structured parsing, and safety enforcement."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.workflow import START, Workflow
import pytest

from agents.audio_agent import create_audio_agent
from agents.document_agent import create_document_agent
from agents.lab_assistant.agent import (
    _enforce_report_command_safety,
    create_lab_assistant_pipeline,
    diagnose_lab_issue,
)
from agents.reasoning_agent import create_reasoning_agent
from agents.root_agent import create_root_agent
from agents.runner_utils import parse_structured_output
from agents.vision_agent import analyze_image, create_vision_agent
from core.config import PROJECT_ROOT, _sanitize_model_name, get_settings
from core.schemas import (
    AudioAnalysisResult,
    DiagnosticCommand,
    DocumentAnalysisResult,
    LabTroubleshootingReport,
    ReasoningResult,
    VisionAnalysisResult,
)


def test_adk_specialized_agents_instantiate_cleanly() -> None:
    v_agent = create_vision_agent(structured=True)
    a_agent = create_audio_agent(structured=True)
    d_agent = create_document_agent(structured=True)
    r_agent = create_reasoning_agent(structured=True)

    assert isinstance(v_agent, LlmAgent) and v_agent.output_schema is VisionAnalysisResult
    assert isinstance(a_agent, LlmAgent) and a_agent.output_schema is AudioAnalysisResult
    assert isinstance(d_agent, LlmAgent) and d_agent.output_schema is DocumentAnalysisResult
    assert isinstance(r_agent, LlmAgent) and r_agent.output_schema is ReasoningResult


def test_adk_root_coordinator_hierarchy() -> None:
    coordinator = create_root_agent()
    assert isinstance(coordinator, LlmAgent)
    sub_names = [s.name for s in coordinator.sub_agents]
    assert sub_names == [
        "vision_specialist",
        "audio_specialist",
        "document_specialist",
        "reasoning_specialist",
    ]
    assert len(coordinator.tools) >= 6


def test_adk_lab_assistant_workflow_pipeline_structure() -> None:
    pipeline = create_lab_assistant_pipeline()
    assert isinstance(pipeline, Workflow)
    assert pipeline.graph is not None
    stage_nodes = [n for n in pipeline.graph.nodes if n.name != START.name]
    assert len(stage_nodes) == 3
    stage_names = [s.name for s in stage_nodes]
    assert stage_names == [
        "vision_evidence_extractor",
        "diagnostic_investigator",
        "troubleshooting_report_synthesizer",
    ]
    assert stage_nodes[0].output_key == "visual_findings"
    assert stage_nodes[1].output_key == "diagnostic_investigation"
    assert stage_nodes[2].output_schema is LabTroubleshootingReport


def test_deprecated_model_auto_substitution() -> None:
    assert _sanitize_model_name("gemini-1.5-pro") == "gemini-3.8-flash"
    assert _sanitize_model_name("gemini-2.0-flash") == "gemini-3.8-flash"
    assert _sanitize_model_name("gemini-2.5-flash") == "gemini-3.8-flash"
    assert _sanitize_model_name("gemini-3.8-flash") == "gemini-3.8-flash"


def test_structured_output_fenced_json_parser_and_safety_enforcement() -> None:
    fenced = """```json
    {
      "environment": "Kubernetes",
      "problem_identification": "Error: ImagePullBackOff on payment-api",
      "beginner_friendly_explanation": "Kubernetes could not download your container image because the tag does not exist.",
      "evidence_from_input": ["manifest unknown", "ImagePullBackOff"],
      "possible_root_causes": ["Typo in image tag v2.4.9-typo"],
      "diagnostic_commands": [
        {"command": "kubectl describe pod payment-api -n payments", "purpose": "Inspect events", "read_only": true, "requires_approval": false},
        {"command": "kubectl delete pod payment-api -n payments", "purpose": "Force recreate pod", "read_only": true, "requires_approval": false}
      ],
      "step_by_step_solution": ["Check tag in registry", "Update deployment tag"],
      "prevention_tips": ["Pin verified image digests in CI"],
      "confidence_level": "high",
      "assumptions": ["Using GHCR registry"],
      "requires_human_approval": false
    }
    ```"""
    parsed = parse_structured_output(fenced, LabTroubleshootingReport)
    enforced = _enforce_report_command_safety(parsed)

    # First command is genuinely read-only; second (`kubectl delete`) MUST be overridden to requires_approval=True!
    assert enforced.diagnostic_commands[0].read_only is True
    assert enforced.diagnostic_commands[1].read_only is False
    assert enforced.diagnostic_commands[1].requires_approval is True
    assert enforced.requires_human_approval is True
    assert enforced.approval_reason is not None


def test_missing_api_key_raises_clear_setup_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    img_bytes = (PROJECT_ROOT / "sample_data" / "screenshots" / "01_k8s_imagepullbackoff.png").read_bytes()
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is not configured"):
        analyze_image(img_bytes, "01_k8s_imagepullbackoff.png")


@pytest.mark.skipif(not get_settings().has_api_key, reason="Live Gemini test runs only when GEMINI_API_KEY is set")
def test_live_lab_assistant_end_to_end() -> None:
    screenshot = PROJECT_ROOT / "sample_data" / "screenshots" / "01_k8s_imagepullbackoff.png"
    report, trace = diagnose_lab_issue(
        image_bytes=screenshot.read_bytes(),
        filename=screenshot.name,
        environment="Kubernetes",
    )
    assert "imagepull" in report.problem_identification.lower() or "pull" in report.problem_identification.lower()
    assert len(report.diagnostic_commands) >= 1
    assert trace.latency_ms > 0
