"""Real-time bidirectional voice interaction via the Gemini Live API (`gemini-3.8-live`).

NOTE: This module implements real-time WebSocket streaming with `client.aio.live.connect`
and is intentionally separated from prerecorded file analysis in `agents/audio_agent/agent.py`.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import time

from google import genai
from google.genai import types

from agents.audio_agent.prompts import LIVE_VOICE_SYSTEM_INSTRUCTION
from core.config import get_settings
from core.cost_tracker import GLOBAL_COST_TRACKER, estimate_tokens_fallback
from core.safety import ValidationError, validate_prompt_input
from tools.audio_processing import convert_wav_to_pcm16_16khz, wrap_pcm24k_as_wav


@dataclass
class LiveVoiceTurnResult:
    """Result of a real-time Gemini Live API bidirectional WebSocket exchange."""

    connected_model: str
    connection_state: str
    input_transcript: str
    output_transcript: str
    audio_wav_bytes: bytes | None
    latency_ms: float


async def run_live_voice_turn_async(
    wav_audio_bytes: bytes | None = None,
    text_message: str | None = None,
    system_instruction: str = LIVE_VOICE_SYSTEM_INSTRUCTION,
) -> LiveVoiceTurnResult:
    """Open a real-time WebSocket session to `gemini-3.8-live`, stream audio or text, and receive spoken audio + transcripts."""
    settings = get_settings()
    api_key = settings.require_api_key()

    if not wav_audio_bytes and not (text_message and text_message.strip()):
        raise ValidationError("Provide either recorded microphone WAV audio or a text message for the Live session.")

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=types.Content(parts=[types.Part(text=system_instruction)]),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
    )

    pcm_in = b""
    if wav_audio_bytes:
        pcm_in = convert_wav_to_pcm16_16khz(wav_audio_bytes)

    clean_text = validate_prompt_input(text_message) if (text_message and text_message.strip()) else ""

    start_ts = time.perf_counter()
    pcm_out_chunks: list[bytes] = []
    in_transcript_parts: list[str] = []
    out_transcript_parts: list[str] = []

    async with client.aio.live.connect(model=settings.live_model, config=config) as session:
        if pcm_in:
            # Stream 16kHz 16-bit mono PCM in 32KB (~1 second) frames, then signal Hybrid VAD end-of-speech
            chunk_size = 32_000
            for offset in range(0, len(pcm_in), chunk_size):
                await session.send_realtime_input(
                    audio=types.Blob(
                        data=pcm_in[offset : offset + chunk_size],
                        mime_type="audio/pcm;rate=16000",
                    )
                )
            await session.send_realtime_input(audio_stream_end=True)

        if clean_text:
            await session.send_realtime_input(text=clean_text)

        async for response in session.receive():
            content = response.server_content
            if content:
                if content.model_turn and content.model_turn.parts:
                    for part in content.model_turn.parts:
                        if part.inline_data and part.inline_data.data:
                            pcm_out_chunks.append(part.inline_data.data)
                        elif getattr(part, "text", None):
                            out_transcript_parts.append(part.text)
                if getattr(content, "input_transcription", None) and content.input_transcription.text:
                    in_transcript_parts.append(content.input_transcription.text)
                if getattr(content, "output_transcription", None) and content.output_transcription.text:
                    out_transcript_parts.append(content.output_transcription.text)
                if getattr(content, "turn_complete", False):
                    break

    latency_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
    raw_pcm_out = b"".join(pcm_out_chunks)
    playable_wav = wrap_pcm24k_as_wav(raw_pcm_out, sample_rate=24000) if raw_pcm_out else None

    in_transcript = "".join(in_transcript_parts).strip() or clean_text
    out_transcript = "".join(out_transcript_parts).strip()

    GLOBAL_COST_TRACKER.record(
        agent_name="gemini_live_voice",
        model=settings.live_model,
        input_tokens=estimate_tokens_fallback(in_transcript, len(pcm_in)),
        output_tokens=estimate_tokens_fallback(out_transcript, len(raw_pcm_out)),
        latency_ms=latency_ms,
        cached=False,
    )

    return LiveVoiceTurnResult(
        connected_model=settings.live_model,
        connection_state="completed_turn",
        input_transcript=in_transcript,
        output_transcript=out_transcript,
        audio_wav_bytes=playable_wav,
        latency_ms=latency_ms,
    )


def run_live_voice_turn(
    wav_audio_bytes: bytes | None = None,
    text_message: str | None = None,
    system_instruction: str = LIVE_VOICE_SYSTEM_INSTRUCTION,
) -> LiveVoiceTurnResult:
    """Synchronous helper for running a Gemini Live API voice turn from Streamlit or CLI."""
    coro_factory = lambda: run_live_voice_turn_async(
        wav_audio_bytes=wav_audio_bytes,
        text_message=text_message,
        system_instruction=system_instruction,
    )
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro_factory())

    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(lambda: asyncio.run(coro_factory())).result()
