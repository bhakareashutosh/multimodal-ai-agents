"""Example 03 — Giving an Agent Ears (Audio Agent & Gemini Live Overview)

================================================================================
WHAT WE ARE BUILDING
  1. Prerecorded Audio Understanding: An ADK Audio Agent that listens to a WAV
     incident recording (`01_kubernetes_crashloop_question.wav`), transcribes it,
     extracts technical details, and answers the spoken question.
  2. Optional Real-Time Bidirectional Voice (`--live` flag): Demonstrates opening
     a WebSocket session to `gemini-3.8-live` via `client.aio.live.connect`.

WHY IT MATTERS
  Multimodal voice interfaces come in two distinct architectures:
    - Asynchronous / Prerecorded Audio (`LlmAgent` + `Part.from_bytes`): Best for
      voicemails, incident call recordings, and structured extraction.
    - Real-Time Bidirectional Streaming (`gemini-3.8-live` over WebSockets): Best
      for low-latency conversational voice assistants with barge-in support.

PREREQUISITES
  - `GEMINI_API_KEY` set in `.env`
  - Sample audio generated (`python sample_data/generate_samples.py`)

HOW TO EXECUTE
  python examples/03_audio_agent.py
  python examples/03_audio_agent.py --live

EXPECTED OUTPUT
  - Audio metadata (sample rate, duration, estimated tokens)
  - Structured `AudioAnalysisResult` with transcript, extracted technical entities,
    and recommended DevOps solution.

WHAT PARTICIPANTS SHOULD LEARN
  - When to use ADK prerecorded audio analysis vs Gemini Live API WebSockets.
================================================================================
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.audio_agent import analyze_audio, run_live_voice_turn
from core.config import PROJECT_ROOT, get_settings
from core.logging_utils import configure_logging
from sample_data.generate_samples import generate_audio_samples
from tools.audio_processing import preprocess_audio_bytes


def main() -> None:
    parser = argparse.ArgumentParser(description="Workshop Example 03: Audio Agent & Gemini Live")
    parser.add_argument("--live", action="store_true", help="Also test a live WebSocket turn with gemini-3.8-live")
    args = parser.parse_args()

    configure_logging()
    settings = get_settings()
    print("=== Workshop Example 03: Audio Agent ('Ears') ===")

    audio_path = PROJECT_ROOT / "sample_data" / "audio" / "01_kubernetes_crashloop_question.wav"
    if not audio_path.exists():
        generate_audio_samples()

    audio_bytes = audio_path.read_bytes()
    _, mime_type, meta = preprocess_audio_bytes(audio_bytes, audio_path.name)
    print(f"Loaded Audio Clip : {audio_path.name} ({mime_type})")
    print(f"Audio Metadata    : {meta}")

    if not settings.has_api_key:
        print("\n[Setup Needed] Set GEMINI_API_KEY in `.env` to run live Gemini Audio & Live API calls.")
        return

    print("\n[Part A] Running Prerecorded Audio Analysis via ADK AudioAgent...")
    result, trace = analyze_audio(audio_bytes=audio_bytes, filename=audio_path.name)
    print(f"Transcript        : {result.transcript}")
    print(f"Summary           : {result.summary}")
    print(f"Spoken Questions  : {result.spoken_questions}")
    print(f"Technical Details : {result.extracted_technical_details}")
    print(f"Agent Answer      :\n{result.recommended_response}")
    print(f"[Telemetry] model={trace.model_used} | latency={trace.latency_ms}ms | ~${trace.estimated_cost_usd:.6f}")

    if args.live:
        print(f"\n[Part B] Connecting to Real-Time Gemini Live API ({settings.live_model})...")
        live_res = run_live_voice_turn(wav_audio_bytes=audio_bytes)
        print(f"Connection State  : {live_res.connection_state}")
        print(f"Input Transcript  : {live_res.input_transcript}")
        print(f"Spoken Response   : {live_res.output_transcript}")
        print(f"Audio Returned    : {len(live_res.audio_wav_bytes or b'')} WAV bytes ({live_res.latency_ms}ms)")


if __name__ == "__main__":
    main()
