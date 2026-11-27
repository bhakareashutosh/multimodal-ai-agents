"""Reasoning Specialist Agent ('Brain') implemented with Google ADK LlmAgent."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from agents.reasoning_agent.prompts import (
    REASONING_AGENT_INSTRUCTION,
    REASONING_DELEGATE_INSTRUCTION,
)
from agents.runner_utils import execute_adk_agent
from core.config import get_settings
from core.safety import validate_prompt_input
from core.schemas import AgentExecutionTrace, ReasoningResult
from memory.memory_manager import GLOBAL_MEMORY
from tools.diagnostic_tools import (
    request_remediation_approval,
    simulate_diagnostic_check,
    suggest_diagnostic_commands,
)
from tools.knowledge_search import search_troubleshooting_kb


def create_reasoning_agent(
    model: str | None = None,
    structured: bool = True,
    name: str | None = None,
) -> LlmAgent:
    """Build a fresh Google ADK Reasoning `LlmAgent` ('Brain')."""
    settings = get_settings()
    selected_model = model or settings.reasoning_model

    if structured:
        return LlmAgent(
            name=name or "reasoning_agent",
            model=selected_model,
            description=(
                "Correlates visual, audio, and document context to determine root causes "
                "and produce concise, evidence-backed engineering solutions."
            ),
            instruction=REASONING_AGENT_INSTRUCTION,
            output_schema=ReasoningResult,
            disallow_transfer_to_parent=True,
            disallow_transfer_to_peers=True,
        )

    return LlmAgent(
        name=name or "reasoning_specialist",
        model=selected_model,
        description=(
            "Reasoning specialist ('Brain') for multi-signal root-cause correlation, "
            "diagnostic simulation, and remediation planning."
        ),
        instruction=REASONING_DELEGATE_INSTRUCTION,
        tools=[
            search_troubleshooting_kb,
            suggest_diagnostic_commands,
            simulate_diagnostic_check,
            request_remediation_approval,
        ],
    )


def synthesize_reasoning(
    problem_statement: str,
    visual_context: str = "",
    audio_context: str = "",
    document_context: str = "",
    user_id: str = "workshop_user",
    session_id: str = "reasoning_session",
) -> tuple[ReasoningResult, AgentExecutionTrace]:
    """Combine multimodal context and memory to produce a structured root-cause conclusion."""
    clean_statement = validate_prompt_input(problem_statement)
    memory_summary = GLOBAL_MEMORY.build_context_summary(
        user_id=user_id,
        session_id=session_id,
        query=clean_statement,
    )

    sections = [f"Primary Engineering Question / Problem:\n{clean_statement}"]
    if visual_context.strip():
        sections.append(f"Visual / Screenshot Context:\n{visual_context.strip()}")
    if audio_context.strip():
        sections.append(f"Audio / Spoken Context:\n{audio_context.strip()}")
    if document_context.strip():
        sections.append(f"Document / Configuration Context:\n{document_context.strip()}")
    sections.append(f"Session & Long-Term Memory Context:\n{memory_summary}")

    combined_prompt = "\n\n".join(sections)
    agent = create_reasoning_agent(structured=True)
    _, result, trace = execute_adk_agent(
        agent=agent,
        prompt_text=combined_prompt,
        user_id=user_id,
        session_id=session_id,
        schema_cls=ReasoningResult,
    )
    assert result is not None

    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="user",
        content=clean_statement,
        modality="multimodal",
    )
    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="assistant",
        content=result.root_cause_conclusion,
        modality="text",
        agent_name=agent.name,
    )
    return result, trace
