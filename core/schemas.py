"""Pydantic structured output schemas for all workshop agents and API responses."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class VisionAnalysisResult(BaseModel):
    """Structured output returned by the Vision Agent ('Eyes')."""

    visual_description: str = Field(
        description="Clear description of what appears in the image or screenshot."
    )
    detected_text_or_logs: list[str] = Field(
        default_factory=list,
        description="Important terminal lines, log messages, or labels visible in the image.",
    )
    ui_elements_and_diagrams: list[str] = Field(
        default_factory=list,
        description="Recognized UI controls, dashboard panels, or architecture diagram components.",
    )
    identified_error: Optional[str] = Field(
        default=None,
        description="Primary error code or failure message detected, or null if none.",
    )
    severity: Literal["info", "warning", "error", "critical"] = Field(
        default="info",
        description="Estimated technical severity based on visual evidence.",
    )
    likely_cause: str = Field(
        description="Concise explanation of the most probable cause behind what is shown."
    )
    troubleshooting_steps: list[str] = Field(
        default_factory=list,
        description="Ordered, actionable steps to resolve or investigate the issue.",
    )
    recommended_commands: list[str] = Field(
        default_factory=list,
        description="Safe, read-only CLI commands to gather deeper diagnostic evidence.",
    )
    confidence: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0.",
    )


class AudioAnalysisResult(BaseModel):
    """Structured output returned by the Audio Agent ('Ears')."""

    transcript: str = Field(
        description="Accurate transcription of the spoken content in the audio clip."
    )
    summary: str = Field(
        description="Concise summary of the recording."
    )
    spoken_questions: list[str] = Field(
        default_factory=list,
        description="Explicit or implicit questions asked by the speaker.",
    )
    extracted_technical_details: list[str] = Field(
        default_factory=list,
        description="Commands, service names, error codes, metrics, or configurations mentioned.",
    )
    recommended_response: str = Field(
        description="Helpful, technically accurate answer addressing the speaker's request."
    )
    detected_language: str = Field(
        default="en",
        description="BCP-47 or plain-name primary language detected in the audio.",
    )
    confidence: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0.",
    )


class DocumentAnalysisResult(BaseModel):
    """Structured output returned by the Document Agent."""

    document_title_or_type: str = Field(
        description="Inferred title or category of the technical document (e.g., Runbook, Config, Postmortem)."
    )
    summary: str = Field(
        description="Executive technical summary of the document."
    )
    answer: str = Field(
        description="Direct answer to the user's question grounded in the document."
    )
    extracted_configs_and_errors: list[str] = Field(
        default_factory=list,
        description="Key configuration parameters, thresholds, ports, or error codes found.",
    )
    supporting_references: list[str] = Field(
        default_factory=list,
        description="Supporting quotes, section headers, or page citations from the document.",
    )
    follow_up_suggestions: list[str] = Field(
        default_factory=list,
        description="Suggested next checks or questions based on the document.",
    )
    confidence: float = Field(
        default=0.9,
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0.",
    )


class ReasoningResult(BaseModel):
    """Structured synthesis returned by the Reasoning Agent ('Brain') without exposing hidden CoT."""

    concise_explanation: str = Field(
        description="Clear, direct explanation synthesizing all available multimodal context."
    )
    supporting_evidence: list[str] = Field(
        default_factory=list,
        description="Concrete facts gathered from visual, audio, document, or tool inputs.",
    )
    assumptions: list[str] = Field(
        default_factory=list,
        description="Explicit assumptions made where context is incomplete.",
    )
    root_cause_conclusion: str = Field(
        description="Most probable root cause supported by the evidence."
    )
    actionable_solutions: list[str] = Field(
        default_factory=list,
        description="Prioritized remediation steps.",
    )
    confidence_level: Literal["low", "medium", "high"] = Field(
        default="high",
        description="Calibrated qualitative confidence level.",
    )


class DiagnosticCommand(BaseModel):
    """A recommended CLI command annotated with safety metadata."""

    command: str = Field(description="Exact CLI command string.")
    purpose: str = Field(description="What this command checks or fixes.")
    read_only: bool = Field(
        default=True,
        description="True when the command only inspects state and makes no modifications.",
    )
    requires_approval: bool = Field(
        default=False,
        description="True if executing this command in a real cluster/host alters state.",
    )


class LabTroubleshootingReport(BaseModel):
    """Complete structured diagnostic report produced by the AI DevOps Lab Assistant."""

    environment: str = Field(
        description="Target technical environment (Linux, Docker, Kubernetes, or OpenShift)."
    )
    problem_identification: str = Field(
        description="Clear identification of the detected error or failure state."
    )
    beginner_friendly_explanation: str = Field(
        description="Jargon-free explanation suitable for a student learning the platform."
    )
    evidence_from_input: list[str] = Field(
        default_factory=list,
        description="Exact lines, visual cues, or log snippets extracted from the input.",
    )
    possible_root_causes: list[str] = Field(
        default_factory=list,
        description="Ranked list of likely root causes.",
    )
    diagnostic_commands: list[DiagnosticCommand] = Field(
        default_factory=list,
        description="Safe, read-only investigation commands to verify the root cause.",
    )
    step_by_step_solution: list[str] = Field(
        default_factory=list,
        description="Ordered steps to fix the issue safely.",
    )
    prevention_tips: list[str] = Field(
        default_factory=list,
        description="Best practices to prevent this failure in future deployments.",
    )
    confidence_level: Literal["low", "medium", "high"] = Field(
        default="high",
        description="Confidence in the diagnosis (low, medium, or high).",
    )
    assumptions: list[str] = Field(
        default_factory=list,
        description="Assumptions made about the student's lab setup.",
    )
    requires_human_approval: bool = Field(
        default=False,
        description="True when any suggested remediation modifies services, pods, or disk state.",
    )
    approval_reason: Optional[str] = Field(
        default=None,
        description="Explanation of why human approval is advised before applying fixes.",
    )


class AgentExecutionTrace(BaseModel):
    """Telemetry metadata capturing agent routing, tool activity, latency, and token cost."""

    request_id: str
    agents_involved: list[str] = Field(default_factory=list)
    tools_called: list[dict[str, Any]] = Field(default_factory=list)
    model_used: str = ""
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0
    cached: bool = False
