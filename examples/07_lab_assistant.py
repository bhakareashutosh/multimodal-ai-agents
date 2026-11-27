"""Example 07 — Capstone: The AI DevOps Lab Assistant (`Workflow`)

================================================================================
WHAT WE ARE BUILDING
  The flagship demonstration of the workshop: a 3-stage Google ADK `Workflow`
  (`START` -> `vision_evidence_extractor` -> `diagnostic_investigator` ->
  `troubleshooting_report_synthesizer`) that diagnoses student lab screenshots
  across Linux, Docker, Kubernetes, and OpenShift, enforces command safety, and
  remembers past lab incidents in SQLite.

WHY IT MATTERS
  Unlike dynamic routing (Example 06), deterministic engineering workflows need
  every stage to run in a guaranteed sequence, passing intermediate findings
  through `session.state` (`output_key`) and finishing with a strict Pydantic
  `LabTroubleshootingReport`.

PREREQUISITES
  - `GEMINI_API_KEY` set in `.env`
  - Sample screenshots generated (`python sample_data/generate_samples.py`)

HOW TO EXECUTE
  python examples/07_lab_assistant.py

EXPECTED OUTPUT
  - Full structured troubleshooting report for `01_k8s_imagepullbackoff.png`:
    Problem Identification, Beginner-Friendly Explanation, Visual Evidence,
    Possible Root Causes, Safe Copyable Commands, Step-by-Step Solution,
    Prevention Tips, Confidence & Assumptions, and SQLite Incident Recall confirmation.

WHAT PARTICIPANTS SHOULD LEARN
  - Combining `SequentialAgent`, `output_key`, read-only diagnostic tools,
    Pydantic `output_schema`, safety verification, and SQLite long-term memory.
================================================================================
"""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.lab_assistant import create_lab_assistant_pipeline, diagnose_lab_issue
from core.config import PROJECT_ROOT, get_settings
from core.logging_utils import configure_logging
from memory.memory_manager import GLOBAL_MEMORY
from sample_data.generate_samples import generate_screenshots


def main() -> None:
    configure_logging()
    settings = get_settings()
    print("=== Workshop Example 07: AI DevOps Lab Assistant (Capstone) ===")

    pipeline = create_lab_assistant_pipeline()
    print(f"ADK Workflow Graph: {pipeline.name}")
    stage_nodes = [n for n in (pipeline.graph.nodes if pipeline.graph else []) if n.name != "__START__"]
    for idx, stage in enumerate(stage_nodes, 1):
        print(f"  Stage {idx}: {stage.name} -> output_key='{getattr(stage, 'output_key', None)}'")

    screenshot = PROJECT_ROOT / "sample_data" / "screenshots" / "01_k8s_imagepullbackoff.png"
    if not screenshot.exists():
        generate_screenshots()

    if not settings.has_api_key:
        print("\n[Setup Needed] Set GEMINI_API_KEY in `.env` to run live Lab Assistant diagnosis.")
        return

    print(f"\nDiagnosing '{screenshot.name}' in environment='Kubernetes'...")
    report, trace = diagnose_lab_issue(
        image_bytes=screenshot.read_bytes(),
        filename=screenshot.name,
        environment="Kubernetes",
        student_notes="I deployed payment-api in my Kubernetes lab and the pod won't start.",
        user_id="capstone_student",
        session_id="capstone_lab_01",
    )

    print("\n================ LAB TROUBLESHOOTING REPORT ================")
    print(f"Environment         : {report.environment}")
    print(f"Problem Identified  : {report.problem_identification}")
    print(f"Confidence Level    : {report.confidence_level.upper()}")
    print(f"\nBeginner Explanation:\n  {report.beginner_friendly_explanation}")
    print("\nEvidence from Screenshot:")
    for ev in report.evidence_from_input:
        print(f"  - {ev}")
    print("\nPossible Root Causes:")
    for rc in report.possible_root_causes:
        print(f"  - {rc}")
    print("\nDiagnostic Commands (Read-Only Verified):")
    for cmd in report.diagnostic_commands:
        badge = "READ-ONLY" if cmd.read_only else "APPROVAL REQUIRED"
        print(f"  [{badge}] $ {cmd.command}\n              # {cmd.purpose}")
    print("\nStep-by-Step Solution:")
    for idx, step in enumerate(report.step_by_step_solution, 1):
        print(f"  {idx}. {step}")
    print("\nPrevention Tips:")
    for tip in report.prevention_tips:
        print(f"  * {tip}")
    print(f"\nAssumptions         : {report.assumptions}")
    print(f"Human Approval Gate : {report.requires_human_approval} ({report.approval_reason or 'Read-only checks safe'})")

    recalled = GLOBAL_MEMORY.long_term.search_incidents(query="ImagePullBackOff", user_id="capstone_student")
    print(f"\nSQLite Memory Check : {len(recalled)} incident(s) stored & retrievable for future sessions.")
    print(f"[Telemetry] stages={' -> '.join(trace.agents_involved)} | latency={trace.latency_ms}ms | ~${trace.estimated_cost_usd:.6f}")


if __name__ == "__main__":
    main()
