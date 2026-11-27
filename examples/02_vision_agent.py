"""Example 02 — Giving an Agent Eyes (Vision Agent)

================================================================================
WHAT WE ARE BUILDING
  A multimodal ADK Vision Agent that inspects a real terminal error screenshot
  (`01_k8s_imagepullbackoff.png`), extracts visual text/errors, and returns a
  validated Pydantic `VisionAnalysisResult`.

WHY IT MATTERS
  Engineers often encounter failures inside terminal windows, dashboards, or
  architecture diagrams where copy-pasting logs isn't possible. Multimodal vision
  lets an agent inspect pixels directly and produce structured JSON output.

PREREQUISITES
  - `GEMINI_API_KEY` set in `.env`
  - Sample screenshots generated (`python sample_data/generate_samples.py`)

HOW TO EXECUTE
  python examples/02_vision_agent.py

EXPECTED OUTPUT
  - Image preprocessing report (dimensions + estimated vision token budget)
  - Structured `VisionAnalysisResult`: visual description, `ImagePullBackOff` error,
    likely cause, troubleshooting steps, and safe read-only `kubectl` commands.

WHAT PARTICIPANTS SHOULD LEARN
  - How to resize/validate image uploads for cost & security before calling Gemini.
  - How `types.Part.from_bytes` + ADK `output_schema` produces type-safe vision outputs.
================================================================================
"""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.vision_agent import analyze_image
from core.config import PROJECT_ROOT, get_settings
from core.logging_utils import configure_logging
from sample_data.generate_samples import generate_screenshots
from tools.image_analysis import preprocess_image_bytes


def main() -> None:
    configure_logging()
    settings = get_settings()
    print("=== Workshop Example 02: Vision Agent ('Eyes') ===")

    screenshot_path = PROJECT_ROOT / "sample_data" / "screenshots" / "01_k8s_imagepullbackoff.png"
    if not screenshot_path.exists():
        generate_screenshots()

    raw_bytes = screenshot_path.read_bytes()
    _, _, meta = preprocess_image_bytes(raw_bytes, screenshot_path.name)
    print(f"Loaded Screenshot : {screenshot_path.name}")
    print(f"Dimensions        : {meta['processed_dimensions']} (~{meta['estimated_vision_tokens']} vision tokens)")

    if not settings.has_api_key:
        print("\n[Setup Needed] Set GEMINI_API_KEY in `.env` to run live Gemini Vision analysis.")
        return

    result, trace = analyze_image(
        image_bytes=raw_bytes,
        filename=screenshot_path.name,
        prompt="Analyze this Kubernetes terminal screenshot and provide structured troubleshooting guidance.",
    )

    print("\n--- Structured VisionAnalysisResult ---")
    print(f"1. What Agent Sees : {result.visual_description}")
    print(f"2. Identified Error: {result.identified_error} (severity={result.severity}, confidence={result.confidence:.2f})")
    print(f"3. Likely Cause    : {result.likely_cause}")
    print("4. Troubleshooting Steps:")
    for idx, step in enumerate(result.troubleshooting_steps, 1):
        print(f"   {idx}. {step}")
    print("5. Recommended Read-Only Commands:")
    for cmd in result.recommended_commands:
        print(f"   $ {cmd}")
    print(f"\n[Telemetry] model={trace.model_used} | latency={trace.latency_ms}ms | ~${trace.estimated_cost_usd:.6f}")


if __name__ == "__main__":
    main()
