"""Evaluation suite measuring response correctness, diagnostic usefulness, routing, latency, and cost."""

from evaluation.evaluator import (
    EVALUATION_SCENARIOS,
    evaluate_offline_capabilities,
    run_live_agent_evaluation,
)

__all__ = [
    "EVALUATION_SCENARIOS",
    "evaluate_offline_capabilities",
    "run_live_agent_evaluation",
]
