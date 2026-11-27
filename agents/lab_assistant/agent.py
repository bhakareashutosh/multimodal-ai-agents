"""AI-Powered DevOps Lab Assistant orchestrated as a 3-stage Google ADK `Workflow`."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.workflow import START, Workflow
from google.genai import types

from agents.lab_assistant.prompts import (
    LAB_DIAGNOSTIC_INVESTIGATOR_PROMPT,
    LAB_REPORT_SYNTHESIZER_PROMPT,
    LAB_VISION_EXTRACTOR_PROMPT,
)
from agents.runner_utils import execute_adk_agent
from core.config import get_settings
from core.safety import ValidationError, classify_command_safety, validate_prompt_input
from core.schemas import AgentExecutionTrace, DiagnosticCommand, LabTroubleshootingReport
from memory.memory_manager import GLOBAL_MEMORY
from tools.diagnostic_tools import (
    request_remediation_approval,
    simulate_diagnostic_check,
    suggest_diagnostic_commands,
)
from tools.image_analysis import preprocess_image_bytes
from tools.knowledge_search import search_troubleshooting_kb

SUPPORTED_LAB_ENVIRONMENTS = ("Linux", "Docker", "Kubernetes", "OpenShift")


def create_lab_assistant_pipeline(
    vision_model: str | None = None,
    reasoning_model: str | None = None,
) -> Workflow:
    """Create the 3-stage ADK `Workflow` graph for the AI DevOps Lab Assistant.

    Pipeline stages:
      START -> `vision_evidence_extractor` -> `diagnostic_investigator` -> `troubleshooting_report_synthesizer`
    """
    settings = get_settings()
    v_model = vision_model or settings.default_model
    r_model = reasoning_model or settings.reasoning_model

    stage_1_vision = LlmAgent(
        name="vision_evidence_extractor",
        model=v_model,
        description="Extracts exact error messages, workload names, and log lines from lab screenshots.",
        instruction=LAB_VISION_EXTRACTOR_PROMPT,
        output_key="visual_findings",
        disallow_transfer_to_parent=True,
        disallow_transfer_to_peers=True,
    )

    stage_2_investigator = LlmAgent(
        name="diagnostic_investigator",
        model=v_model,
        description="Queries troubleshooting runbooks and generates safe read-only diagnostic commands.",
        instruction=LAB_DIAGNOSTIC_INVESTIGATOR_PROMPT,
        tools=[
            search_troubleshooting_kb,
            suggest_diagnostic_commands,
            simulate_diagnostic_check,
            request_remediation_approval,
        ],
        output_key="diagnostic_investigation",
        disallow_transfer_to_parent=True,
        disallow_transfer_to_peers=True,
    )

    stage_3_synthesizer = LlmAgent(
        name="troubleshooting_report_synthesizer",
        model=r_model,
        description="Produces a beginner-friendly, structured DevOps troubleshooting report.",
        instruction=LAB_REPORT_SYNTHESIZER_PROMPT,
        output_schema=LabTroubleshootingReport,
        output_key="final_troubleshooting_report",
        disallow_transfer_to_parent=True,
        disallow_transfer_to_peers=True,
    )

    return Workflow(
        name="devops_lab_assistant_pipeline",
        description="End-to-end DevOps Lab Assistant pipeline: Vision -> Diagnostic Tools -> Reasoning Report.",
        edges=[(START, stage_1_vision, stage_2_investigator, stage_3_synthesizer)],
    )


def _enforce_report_command_safety(report: LabTroubleshootingReport) -> LabTroubleshootingReport:
    """Verify every recommended CLI command against deterministic Python safety rules."""
    verified_commands: list[DiagnosticCommand] = []
    any_approval_needed = report.requires_human_approval

    for cmd_obj in report.diagnostic_commands:
        assessment = classify_command_safety(cmd_obj.command)
        verified_commands.append(
            DiagnosticCommand(
                command=cmd_obj.command,
                purpose=cmd_obj.purpose,
                read_only=assessment.read_only,
                requires_approval=assessment.requires_approval,
            )
        )
        if assessment.requires_approval:
            any_approval_needed = True

    report.diagnostic_commands = verified_commands
    if any_approval_needed:
        report.requires_human_approval = True
        if not report.approval_reason:
            report.approval_reason = (
                "One or more remediation steps modify service, container, or cluster state. "
                "Review and confirm manually in your lab before running."
            )
    return report


def diagnose_lab_issue(
    image_bytes: bytes | None = None,
    filename: str = "lab_screenshot.png",
    environment: str = "Kubernetes",
    student_notes: str = "",
    user_id: str = "workshop_student",
    session_id: str = "lab_assistant_session",
) -> tuple[LabTroubleshootingReport, AgentExecutionTrace]:
    """Run the full 3-stage ADK DevOps Lab Assistant on an uploaded screenshot and/or error log."""
    env_clean = environment.strip() if environment else "Kubernetes"
    if env_clean not in SUPPORTED_LAB_ENVIRONMENTS:
        raise ValidationError(
            f"Unsupported lab environment '{env_clean}'. Choose from: {', '.join(SUPPORTED_LAB_ENVIRONMENTS)}"
        )

    if not image_bytes and not (student_notes and student_notes.strip()):
        raise ValidationError("Provide a lab screenshot, terminal notes, or both to run diagnosis.")

    media_parts: list[types.Part] = []
    opt_bytes: bytes | None = None
    img_summary = "No screenshot uploaded (text-only symptom report)."

    if image_bytes:
        opt_bytes, mime_type, img_meta = preprocess_image_bytes(image_bytes, filename)
        media_parts.append(types.Part.from_bytes(data=opt_bytes, mime_type=mime_type))
        img_summary = f"Screenshot '{img_meta['filename']}' ({img_meta['processed_dimensions']})"

    notes_clean = validate_prompt_input(student_notes) if (student_notes and student_notes.strip()) else ""
    memory_context = GLOBAL_MEMORY.build_context_summary(
        user_id=user_id,
        session_id=session_id,
        query=notes_clean or env_clean,
        environment=env_clean,
    )

    prompt = (
        f"Target Lab Environment: {env_clean}\n"
        f"Visual Input: {img_summary}\n"
        f"Student Notes / Context: {notes_clean or 'Please diagnose the error shown in the screenshot.'}\n\n"
        f"Prior Session & Long-Term Lab Memory:\n{memory_context}"
    )

    pipeline = create_lab_assistant_pipeline()
    _, report, trace = execute_adk_agent(
        agent=pipeline,
        prompt_text=prompt,
        media_parts=media_parts,
        user_id=user_id,
        session_id=session_id,
        schema_cls=LabTroubleshootingReport,
        model_hint=get_settings().reasoning_model,
        cache_payload=opt_bytes,
    )
    assert report is not None
    report.environment = env_clean
    report = _enforce_report_command_safety(report)

    # Update short-term session context and persist sanitized incident to SQLite long-term memory
    GLOBAL_MEMORY.short_term.update_state(
        session_id,
        environment=env_clean,
        last_problem=report.problem_identification,
        confidence=report.confidence_level,
    )
    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="user",
        content=f"[{env_clean} Lab] {img_summary} {notes_clean}".strip(),
        modality="image" if image_bytes else "text",
    )
    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="assistant",
        content=f"{report.problem_identification} — {report.beginner_friendly_explanation}",
        modality="text",
        agent_name="devops_lab_assistant_pipeline",
    )
    GLOBAL_MEMORY.long_term.record_incident(
        user_id=user_id,
        session_id=session_id,
        environment=env_clean,
        error_signature=report.problem_identification,
        problem_summary=report.beginner_friendly_explanation,
        root_cause=report.possible_root_causes[0] if report.possible_root_causes else "See troubleshooting report",
        resolution_summary="; ".join(report.step_by_step_solution[:3]),
    )
    GLOBAL_MEMORY.persist_session(user_id=user_id, session_id=session_id)

    return report, trace
