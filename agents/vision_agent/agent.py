"""Vision Specialist Agent ('Eyes') implemented with Google ADK LlmAgent."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.genai import types

from agents.runner_utils import execute_adk_agent
from agents.vision_agent.prompts import VISION_AGENT_INSTRUCTION, VISION_DELEGATE_INSTRUCTION
from core.config import get_settings
from core.safety import validate_prompt_input
from core.schemas import AgentExecutionTrace, VisionAnalysisResult
from memory.memory_manager import GLOBAL_MEMORY
from tools.diagnostic_tools import suggest_diagnostic_commands
from tools.image_analysis import inspect_image_metadata, preprocess_image_bytes
from tools.knowledge_search import search_troubleshooting_kb


def create_vision_agent(
    model: str | None = None,
    structured: bool = True,
    name: str | None = None,
) -> LlmAgent:
    """Build a fresh Google ADK Vision `LlmAgent` instance.

    Args:
        model: Gemini model identifier (defaults to `GEMINI_DEFAULT_MODEL`).
        structured: If True, enforces `VisionAnalysisResult` Pydantic schema;
            if False, equips read-only diagnostic tools for multi-agent delegation.
        name: Optional custom agent identifier.
    """
    settings = get_settings()
    selected_model = model or settings.default_model

    if structured:
        return LlmAgent(
            name=name or "vision_agent",
            model=selected_model,
            description=(
                "Analyzes screenshots, terminal logs, UI layouts, and architecture diagrams, "
                "returning structured visual diagnostics."
            ),
            instruction=VISION_AGENT_INSTRUCTION,
            output_schema=VisionAnalysisResult,
            disallow_transfer_to_parent=True,
            disallow_transfer_to_peers=True,
        )

    return LlmAgent(
        name=name or "vision_specialist",
        model=selected_model,
        description=(
            "Vision specialist ('Eyes') for analyzing uploaded screenshots, terminal errors, "
            "UI elements, and system architecture diagrams."
        ),
        instruction=VISION_DELEGATE_INSTRUCTION,
        tools=[
            inspect_image_metadata,
            search_troubleshooting_kb,
            suggest_diagnostic_commands,
        ],
    )


def analyze_image(
    image_bytes: bytes,
    filename: str = "screenshot.png",
    prompt: str = "Analyze this screenshot, identify any errors, explain the likely cause, and suggest safe troubleshooting steps and commands.",
    user_id: str = "workshop_user",
    session_id: str = "vision_session",
) -> tuple[VisionAnalysisResult, AgentExecutionTrace]:
    """Validate, optimize, and analyze an image with the ADK Vision Agent."""
    clean_prompt = validate_prompt_input(prompt)
    opt_bytes, mime_type, img_meta = preprocess_image_bytes(image_bytes, filename)

    image_part = types.Part.from_bytes(data=opt_bytes, mime_type=mime_type)
    augmented_prompt = (
        f"{clean_prompt}\n\n"
        f"[Image Metadata: file={img_meta['filename']}, dimensions={img_meta['processed_dimensions']}, mime={mime_type}]"
    )

    agent = create_vision_agent(structured=True)
    _, result, trace = execute_adk_agent(
        agent=agent,
        prompt_text=augmented_prompt,
        media_parts=[image_part],
        user_id=user_id,
        session_id=session_id,
        schema_cls=VisionAnalysisResult,
        cache_payload=opt_bytes,
    )
    assert result is not None

    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="user",
        content=f"[Image: {img_meta['filename']}] {clean_prompt}",
        modality="image",
    )
    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="assistant",
        content=f"{result.identified_error or 'Visual Analysis'}: {result.likely_cause}",
        modality="text",
        agent_name=agent.name,
    )
    return result, trace
