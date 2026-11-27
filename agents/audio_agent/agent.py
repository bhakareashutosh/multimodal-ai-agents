"""Prerecorded Audio Specialist Agent ('Ears') implemented with Google ADK LlmAgent."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.genai import types

from agents.audio_agent.prompts import AUDIO_AGENT_INSTRUCTION, AUDIO_DELEGATE_INSTRUCTION
from agents.runner_utils import execute_adk_agent
from core.config import get_settings
from core.safety import validate_prompt_input
from core.schemas import AgentExecutionTrace, AudioAnalysisResult
from memory.memory_manager import GLOBAL_MEMORY
from tools.audio_processing import inspect_audio_metadata, preprocess_audio_bytes
from tools.diagnostic_tools import suggest_diagnostic_commands
from tools.knowledge_search import search_troubleshooting_kb


def create_audio_agent(
    model: str | None = None,
    structured: bool = True,
    name: str | None = None,
) -> LlmAgent:
    """Build a fresh Google ADK Audio `LlmAgent` for prerecorded audio understanding."""
    settings = get_settings()
    selected_model = model or settings.default_model

    if structured:
        return LlmAgent(
            name=name or "audio_agent",
            model=selected_model,
            description=(
                "Processes prerecorded audio files, transcribes spoken questions, extracts "
                "technical details, and returns structured answers."
            ),
            instruction=AUDIO_AGENT_INSTRUCTION,
            output_schema=AudioAnalysisResult,
            disallow_transfer_to_parent=True,
            disallow_transfer_to_peers=True,
        )

    return LlmAgent(
        name=name or "audio_specialist",
        model=selected_model,
        description=(
            "Audio specialist ('Ears') for transcribing uploaded voice recordings, "
            "summarizing spoken incident reports, and answering spoken technical questions."
        ),
        instruction=AUDIO_DELEGATE_INSTRUCTION,
        tools=[
            inspect_audio_metadata,
            search_troubleshooting_kb,
            suggest_diagnostic_commands,
        ],
    )


def analyze_audio(
    audio_bytes: bytes,
    filename: str = "question.wav",
    prompt: str = "Transcribe this audio recording, summarize it, extract any technical details or questions, and provide a helpful technical response.",
    user_id: str = "workshop_user",
    session_id: str = "audio_session",
) -> tuple[AudioAnalysisResult, AgentExecutionTrace]:
    """Validate and analyze a prerecorded audio file using the ADK Audio Agent."""
    clean_prompt = validate_prompt_input(prompt)
    validated_bytes, mime_type, audio_meta = preprocess_audio_bytes(audio_bytes, filename)

    audio_part = types.Part.from_bytes(data=validated_bytes, mime_type=mime_type)
    augmented_prompt = (
        f"{clean_prompt}\n\n"
        f"[Audio Metadata: file={audio_meta['filename']}, mime={mime_type}, size_bytes={audio_meta['size_bytes']}]"
    )

    agent = create_audio_agent(structured=True)
    _, result, trace = execute_adk_agent(
        agent=agent,
        prompt_text=augmented_prompt,
        media_parts=[audio_part],
        user_id=user_id,
        session_id=session_id,
        schema_cls=AudioAnalysisResult,
        cache_payload=validated_bytes,
    )
    assert result is not None

    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="user",
        content=f"[Audio: {audio_meta['filename']}] {result.transcript}",
        modality="audio",
    )
    GLOBAL_MEMORY.short_term.add_turn(
        session_id=session_id,
        role="assistant",
        content=result.recommended_response,
        modality="text",
        agent_name=agent.name,
    )
    return result, trace
