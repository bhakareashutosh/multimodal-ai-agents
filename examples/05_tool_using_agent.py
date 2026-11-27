"""Example 05 — Connecting Safe Tools & Persistent Memory to an ADK Agent

================================================================================
WHAT WE ARE BUILDING
  An ADK `LlmAgent` equipped with Python function tools (`search_troubleshooting_kb`,
  `suggest_diagnostic_commands`, `simulate_diagnostic_check`, `request_remediation_approval`)
  and `ToolContext`-injected persistent SQLite memory (`save_user_preference_tool`).

WHY IT MATTERS
  Eyes and ears let an agent perceive; **tools and memory** let an agent ACT and
  REMEMBER safely. Notice how diagnostic tools are strictly read-only or simulated,
  and any state-changing remediation triggers the Human Approval Gate.

PREREQUISITES
  - `GEMINI_API_KEY` set in `.env`

HOW TO EXECUTE
  python examples/05_tool_using_agent.py

EXPECTED OUTPUT
  - Local verification of SQLite preference storage & command safety classifier.
  - Live ADK tool-calling trace showing exact Python functions invoked by Gemini.

WHAT PARTICIPANTS SHOULD LEARN
  - How Google ADK converts typed Python functions with docstrings into LLM tools.
  - How `ToolContext` shares session state without exposing internal IDs to the LLM.
  - How to enforce read-only diagnostics and human-in-the-loop approval gates.
================================================================================
"""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from google.adk.agents import LlmAgent

from agents.root_agent import recall_past_lab_issues_tool, save_user_preference_tool
from agents.runner_utils import execute_adk_agent
from core.config import get_settings
from core.logging_utils import configure_logging
from core.safety import classify_command_safety
from tools.diagnostic_tools import (
    request_remediation_approval,
    simulate_diagnostic_check,
    suggest_diagnostic_commands,
)
from tools.knowledge_search import search_troubleshooting_kb


def build_tool_agent() -> LlmAgent:
    settings = get_settings()
    return LlmAgent(
        name="safe_ops_tool_agent",
        model=settings.default_model,
        description="DevOps assistant demonstrating ADK tool calling, safety gates, and SQLite memory.",
        instruction=(
            "You are a safety-first DevOps engineer. "
            "Save user preferences when mentioned, search the troubleshooting KB, run simulated checks "
            "when asked, and register any state-changing commands with `request_remediation_approval`."
        ),
        tools=[
            save_user_preference_tool,
            recall_past_lab_issues_tool,
            search_troubleshooting_kb,
            suggest_diagnostic_commands,
            simulate_diagnostic_check,
            request_remediation_approval,
        ],
    )


def main() -> None:
    configure_logging()
    settings = get_settings()
    print("=== Workshop Example 05: Tool-Using Agent & Persistent Memory ===")

    # Demonstrate deterministic safety guardrail locally even before calling LLM
    ro_check = classify_command_safety("kubectl describe pod payment-api -n payments")
    mut_check = classify_command_safety("kubectl rollout restart deployment/payment-api -n payments")
    print(f"Safety Check 1: '{ro_check.command}' -> {ro_check.risk_level} (approval={ro_check.requires_approval})")
    print(f"Safety Check 2: '{mut_check.command}' -> {mut_check.risk_level} (approval={mut_check.requires_approval})")

    if not settings.has_api_key:
        print("\n[Setup Needed] Set GEMINI_API_KEY in `.env` to run live ADK tool-calling execution.")
        return

    agent = build_tool_agent()
    prompt = (
        "Remember that my preferred platform is OpenShift and my skill level is intermediate. "
        "Then simulate a `pod_events` check for `payment-api-7d9c8b6f4-x2k9p`, suggest safe diagnostic commands "
        "for ImagePullBackOff on OpenShift, and request remediation approval to patch the deployment image tag."
    )
    print(f"\nPrompt:\n{prompt}\n")

    response_text, _, trace = execute_adk_agent(
        agent=agent,
        prompt_text=prompt,
        user_id="workshop_student_05",
        session_id="example05_tools_session",
        state_delta={"user_id": "workshop_student_05"},
        enable_cache=False,
    )

    print("--- Tool Calls Executed by ADK ---")
    for call in trace.tools_called:
        print(f"  [{call['agent']}] -> {call['tool']}({call['args']})")
    print(f"\n--- Final Agent Response ---\n{response_text}")
    print(f"\n[Telemetry] latency={trace.latency_ms}ms | ~${trace.estimated_cost_usd:.6f}")


if __name__ == "__main__":
    main()
