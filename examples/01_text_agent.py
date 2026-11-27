"""Example 01 — Your First Google ADK Text Agent

================================================================================
WHAT WE ARE BUILDING
  A foundational conversational AI agent powered by Google Gemini (`gemini-3.8-flash`)
  and Google Agent Development Kit (`LlmAgent` + `Runner` + `InMemorySessionService`).

WHY IT MATTERS
  Before adding eyes (vision), ears (audio), or tools, every ADK system starts with
  three core building blocks:
    1. `LlmAgent` — defines the model, persona, and instructions.
    2. `SessionService` — tracks multi-turn conversation state.
    3. `Runner` — executes the event loop and yields structured events.

PREREQUISITES
  - Python 3.11+ with dependencies installed (`pip install -r requirements.txt`)
  - `GEMINI_API_KEY` set in `.env`

HOW TO EXECUTE
  python examples/01_text_agent.py

EXPECTED OUTPUT
  - Turn 1: Concise explanation of Kubernetes Pods vs Deployments for a beginner.
  - Turn 2: Follow-up answer proving the ADK session remembers Turn 1 context.
  - Telemetry summary showing model, token counts, latency, and estimated USD cost.

WHAT PARTICIPANTS SHOULD LEARN
  - How to instantiate a Google ADK `LlmAgent` without deprecated SDK patterns.
  - How `session_id` preserves short-term conversation context across turns.
================================================================================
"""

from __future__ import annotations

from pathlib import Path
import sys

# Ensure repository root is importable when running `python examples/01_text_agent.py`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from google.adk.agents import LlmAgent

from agents.runner_utils import execute_adk_agent
from core.config import get_settings
from core.logging_utils import configure_logging


def build_first_agent() -> LlmAgent:
    settings = get_settings()
    return LlmAgent(
        name="devops_tutor_agent",
        model=settings.lite_model,
        description="Friendly cloud-native tutor for workshop participants.",
        instruction=(
            "You are a concise, beginner-friendly DevOps & Cloud tutor. "
            "Keep answers under 120 words and use practical examples."
        ),
    )


def main() -> None:
    configure_logging()
    settings = get_settings()
    print("=== Workshop Example 01: Your First Google ADK Agent ===")
    print(f"Configured Lightweight Model: {settings.lite_model}\n")

    agent = build_first_agent()
    print(f"Initialized ADK Agent: name='{agent.name}', model='{agent.model}'")

    if not settings.has_api_key:
        print("\n[Setup Needed] Set GEMINI_API_KEY in `.env` to run live Gemini calls.")
        return

    session_id = "example01_demo_session"

    # Turn 1
    q1 = "My name is Alex, and I'm learning Kubernetes. Explain a Pod vs a Deployment in 3 bullet points."
    print(f"\nUser (Turn 1): {q1}")
    ans1, _, trace1 = execute_adk_agent(agent=agent, prompt_text=q1, session_id=session_id, enable_cache=False)
    print(f"\nAgent:\n{ans1}")
    print(f"[Telemetry] latency={trace1.latency_ms}ms | tokens={trace1.input_tokens}+{trace1.output_tokens} | ~${trace1.estimated_cost_usd:.6f}")

    # Turn 2 — proves short-term ADK session memory
    q2 = "What is my name, and which of those two objects restarts a crashed container replica?"
    print(f"\nUser (Turn 2): {q2}")
    ans2, _, trace2 = execute_adk_agent(agent=agent, prompt_text=q2, session_id=session_id, enable_cache=False)
    print(f"\nAgent:\n{ans2}")
    print(f"[Telemetry] latency={trace2.latency_ms}ms | tokens={trace2.input_tokens}+{trace2.output_tokens} | ~${trace2.estimated_cost_usd:.6f}")


if __name__ == "__main__":
    main()
