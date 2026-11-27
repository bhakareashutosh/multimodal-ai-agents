"""Example 06 — Multi-Agent Orchestration with Google ADK

================================================================================
WHAT WE ARE BUILDING
  A hierarchical multi-agent system where `multimodal_root_coordinator` dynamically
  delegates incoming text, image, audio, and document requests to specialized
  ADK `sub_agents` (`vision_specialist`, `audio_specialist`, `document_specialist`,
  and `reasoning_specialist`).

WHY IT MATTERS
  Monolithic prompts struggle when combining many tools, schemas, and modalities.
  Splitting responsibilities across focused ADK sub-agents keeps prompts modular,
  improves routing accuracy, and makes execution traces observable.

PREREQUISITES
  - `GEMINI_API_KEY` set in `.env`
  - Sample files generated (`python sample_data/generate_samples.py`)

HOW TO EXECUTE
  python examples/06_multi_agent_system.py

EXPECTED OUTPUT
  - Prints the ADK agent tree (`multimodal_root_coordinator` + its 4 sub-agents).
  - Executes a multimodal request with an architecture diagram screenshot and displays
    which agents participated (`trace.agents_involved`) and which tools ran.

WHAT PARTICIPANTS SHOULD LEARN
  - How ADK `sub_agents` enables dynamic LLM-driven agent delegation while
    preserving multimodal `Session` attachments across agent handoffs.
================================================================================
"""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.root_agent import create_root_agent, run_multi_agent_request
from core.config import PROJECT_ROOT, get_settings
from core.logging_utils import configure_logging
from sample_data.generate_samples import generate_all_samples


def main() -> None:
    configure_logging()
    settings = get_settings()
    print("=== Workshop Example 06: Multi-Agent System with Google ADK ===")

    coordinator = create_root_agent()
    print(f"Root Coordinator: {coordinator.name} (model={coordinator.model})")
    for sub in coordinator.sub_agents:
        print(f"  +-- Sub-Agent: {sub.name} (model={sub.model}) — {sub.description}")

    diagram_path = PROJECT_ROOT / "sample_data" / "screenshots" / "06_microservices_architecture.png"
    if not diagram_path.exists():
        generate_all_samples()

    if not settings.has_api_key:
        print("\n[Setup Needed] Set GEMINI_API_KEY in `.env` to execute live multi-agent routing.")
        return

    print(f"\nSending architecture screenshot '{diagram_path.name}' to Root Coordinator...")
    answer, trace = run_multi_agent_request(
        prompt=(
            "Inspect this architecture & health diagram, identify which service is degraded, "
            "and recommend read-only Kubernetes investigation commands."
        ),
        image_upload=(diagram_path.read_bytes(), diagram_path.name),
        user_id="workshop_student_06",
        session_id="example06_multi_agent",
    )

    print(f"\nAgents Involved : {' -> '.join(trace.agents_involved)}")
    print(f"Tools Invoked   : {[t['tool'] for t in trace.tools_called]}")
    print(f"\n--- Coordinated Answer ---\n{answer}")
    print(f"\n[Telemetry] latency={trace.latency_ms}ms | tokens={trace.input_tokens}+{trace.output_tokens} | ~${trace.estimated_cost_usd:.6f}")


if __name__ == "__main__":
    main()
