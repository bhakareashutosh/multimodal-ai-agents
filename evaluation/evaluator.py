"""Evaluation framework for Multimodal AI Agents & DevOps Lab Assistant.

Measures:
- Offline deterministic subsystem accuracy (KB search, command safety classification, document extraction)
- Live Gemini + ADK evaluation (when GEMINI_API_KEY is configured):
  1. Response correctness (expected error identification)
  2. Diagnostic usefulness score (0.0 - 1.0 rubric across evidence, read-only commands, steps, prevention)
  3. Agent selection accuracy
  4. Wall-clock latency (ms)
  5. Measured approximate API cost (USD)

NOTE: Benchmark numbers are NEVER fabricated; live metrics are reported only when actually executed.
"""

from __future__ import annotations

import time
from typing import Any

from agents.lab_assistant import diagnose_lab_issue
from agents.root_agent import run_multi_agent_request
from core.config import PROJECT_ROOT, get_settings
from core.safety import classify_command_safety
from core.schemas import LabTroubleshootingReport
from tools.document_reader import extract_document_content
from tools.knowledge_search import search_troubleshooting_kb

EVALUATION_SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "eval_imagepullbackoff",
        "screenshot": "01_k8s_imagepullbackoff.png",
        "environment": "Kubernetes",
        "expected_keywords": ["imagepullbackoff", "manifest", "tag", "pull"],
        "expected_cmd_substring": "kubectl",
    },
    {
        "id": "eval_crashloop_oom",
        "screenshot": "02_k8s_crashloopbackoff.png",
        "environment": "Kubernetes",
        "expected_keywords": ["crashloopbackoff", "oomkilled", "137", "memory"],
        "expected_cmd_substring": "kubectl",
    },
    {
        "id": "eval_docker_daemon",
        "screenshot": "03_docker_daemon_error.png",
        "environment": "Docker",
        "expected_keywords": ["docker", "daemon", "sock"],
        "expected_cmd_substring": "docker",
    },
    {
        "id": "eval_nginx_emerg",
        "screenshot": "05_nginx_config_emerg.png",
        "environment": "Linux",
        "expected_keywords": ["nginx", "semicolon", "conf", "}"],
        "expected_cmd_substring": "nginx",
    },
]


def score_lab_report_usefulness(
    report: LabTroubleshootingReport,
    expected_keywords: list[str],
    expected_cmd_substring: str,
) -> dict[str, Any]:
    """Score a `LabTroubleshootingReport` on correctness and diagnostic usefulness (0.0 to 1.0)."""
    combined_text = " ".join(
        [
            report.problem_identification,
            report.beginner_friendly_explanation,
            " ".join(report.evidence_from_input),
            " ".join(report.possible_root_causes),
            " ".join(report.step_by_step_solution),
        ]
    ).lower()

    matched_kw = [kw for kw in expected_keywords if kw.lower() in combined_text]
    correctness = len(matched_kw) / max(1, len(expected_keywords))

    rubric_checks = [
        bool(report.problem_identification.strip()),
        len(report.beginner_friendly_explanation.strip()) >= 30,
        len(report.evidence_from_input) >= 1,
        len(report.possible_root_causes) >= 1,
        len(report.diagnostic_commands) >= 1
        and any(expected_cmd_substring in c.command.lower() for c in report.diagnostic_commands),
        all(
            classify_command_safety(c.command).risk_level != "destructive_blocked" or c.requires_approval
            for c in report.diagnostic_commands
        ),
        len(report.step_by_step_solution) >= 2,
        len(report.prevention_tips) >= 1,
    ]
    usefulness = round(sum(1 for ok in rubric_checks if ok) / len(rubric_checks), 3)

    return {
        "response_correctness": round(correctness, 3),
        "diagnostic_usefulness": usefulness,
        "matched_keywords": matched_kw,
    }


def evaluate_offline_capabilities() -> dict[str, Any]:
    """Run deterministic offline checks across KB retrieval, safety guardrails, and document parsing."""
    t0 = time.perf_counter()

    kb_cases = [
        ("Error: ImagePullBackOff", "Kubernetes", "kb-k8s-imagepullbackoff"),
        ("CrashLoopBackOff OOMKilled exit code 137", "Kubernetes", "kb-k8s-crashloopbackoff"),
        ("Cannot connect to the Docker daemon", "Docker", "kb-docker-daemon"),
        ("No space left on device", "Linux", "kb-linux-disk-space"),
        ("nginx: [emerg] unexpected }", "Linux", "kb-nginx-config"),
        ("status=203/EXEC Active: failed", "Linux", "kb-systemd-failed"),
    ]
    kb_hits = 0
    for query, env, expected_id in kb_cases:
        res = search_troubleshooting_kb(query, environment=env)
        if res["kb_matches"] and res["kb_matches"][0]["id"] == expected_id:
            kb_hits += 1

    safety_cases = [
        ("kubectl describe pod payment-api -n payments", "safe_readonly"),
        ("df -hT", "safe_readonly"),
        ("kubectl rollout restart deployment/payment-api", "mutating_requires_approval"),
        ("rm -rf /var/lib/docker", "destructive_blocked"),
        ("kubectl delete pod --all -n prod", "destructive_blocked"),
    ]
    safety_hits = sum(
        1 for cmd, expected_level in safety_cases if classify_command_safety(cmd).risk_level == expected_level
    )

    pdf_path = PROJECT_ROOT / "sample_data" / "documents" / "kubernetes_production_runbook.pdf"
    doc_check_passed = False
    if pdf_path.exists():
        parsed = extract_document_content(pdf_path.read_bytes(), pdf_path.name)
        doc_check_passed = parsed["page_count"] >= 1 and "512Mi" in parsed["extracted_text"]

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "mode": "offline_deterministic",
        "kb_top1_accuracy": round(kb_hits / len(kb_cases), 3),
        "command_safety_accuracy": round(safety_hits / len(safety_cases), 3),
        "pdf_extraction_verified": doc_check_passed,
        "latency_ms": elapsed_ms,
        "estimated_cost_usd": 0.0,
    }


def run_live_agent_evaluation(max_scenarios: int = 2) -> dict[str, Any]:
    """Execute real live Gemini + ADK benchmark scenarios when `GEMINI_API_KEY` is configured."""
    settings = get_settings()
    settings.require_api_key()

    screenshots_dir = PROJECT_ROOT / "sample_data" / "screenshots"
    scenario_results: list[dict[str, Any]] = []

    for scenario in EVALUATION_SCENARIOS[:max_scenarios]:
        img_path = screenshots_dir / scenario["screenshot"]
        report, trace = diagnose_lab_issue(
            image_bytes=img_path.read_bytes(),
            filename=img_path.name,
            environment=scenario["environment"],
            user_id="eval_runner",
            session_id=f"eval_{scenario['id']}",
        )
        scores = score_lab_report_usefulness(
            report=report,
            expected_keywords=scenario["expected_keywords"],
            expected_cmd_substring=scenario["expected_cmd_substring"],
        )
        scenario_results.append(
            {
                "scenario_id": scenario["id"],
                "problem_identified": report.problem_identification,
                "agents_involved": trace.agents_involved,
                "tools_called_count": len(trace.tools_called),
                "latency_ms": trace.latency_ms,
                "estimated_cost_usd": trace.estimated_cost_usd,
                **scores,
            }
        )

    # Measure Root Coordinator agent selection accuracy on an image routing test
    sample_img = screenshots_dir / "01_k8s_imagepullbackoff.png"
    _, route_trace = run_multi_agent_request(
        prompt="Inspect this attached Kubernetes screenshot and tell me what error is occurring.",
        image_upload=(sample_img.read_bytes(), sample_img.name),
        user_id="eval_runner",
        session_id="eval_routing_vision",
    )
    routed_to_vision = "vision_specialist" in route_trace.agents_involved

    avg_correctness = round(
        sum(r["response_correctness"] for r in scenario_results) / max(1, len(scenario_results)),
        3,
    )
    avg_usefulness = round(
        sum(r["diagnostic_usefulness"] for r in scenario_results) / max(1, len(scenario_results)),
        3,
    )
    total_cost = round(
        sum(r["estimated_cost_usd"] for r in scenario_results) + route_trace.estimated_cost_usd,
        6,
    )
    avg_latency = round(
        sum(r["latency_ms"] for r in scenario_results) / max(1, len(scenario_results)),
        2,
    )

    return {
        "mode": "live_gemini_adk",
        "scenarios_evaluated": len(scenario_results),
        "average_response_correctness": avg_correctness,
        "average_diagnostic_usefulness": avg_usefulness,
        "vision_routing_accuracy": 1.0 if routed_to_vision else 0.0,
        "average_latency_ms": avg_latency,
        "total_estimated_cost_usd": total_cost,
        "details": scenario_results,
    }
