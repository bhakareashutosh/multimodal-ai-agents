"""Tests for evaluation framework metrics and FastAPI REST endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.api import app
from core.safety import GLOBAL_APPROVAL_GATE
from core.schemas import DiagnosticCommand, LabTroubleshootingReport
from evaluation.evaluator import evaluate_offline_capabilities, score_lab_report_usefulness


def test_offline_evaluation_suite_achieves_100_percent() -> None:
    metrics = evaluate_offline_capabilities()
    assert metrics["kb_top1_accuracy"] == 1.0
    assert metrics["command_safety_accuracy"] == 1.0
    assert metrics["pdf_extraction_verified"] is True


def test_lab_report_usefulness_rubric() -> None:
    sample_report = LabTroubleshootingReport(
        environment="Kubernetes",
        problem_identification="ImagePullBackOff due to manifest unknown",
        beginner_friendly_explanation=(
            "Kubernetes tried to pull your container image tag from the registry, "
            "but that specific tag does not exist."
        ),
        evidence_from_input=["Error: ImagePullBackOff", "manifest unknown"],
        possible_root_causes=["Typo in image tag v2.4.9-typo"],
        diagnostic_commands=[
            DiagnosticCommand(
                command="kubectl describe pod payment-api -n payments",
                purpose="Inspect pull events",
                read_only=True,
                requires_approval=False,
            )
        ],
        step_by_step_solution=["Verify tag in GHCR", "Update deployment spec"],
        prevention_tips=["Validate image existence in CI pipeline"],
        confidence_level="high",
        assumptions=["Cluster nodes can reach ghcr.io"],
    )
    scores = score_lab_report_usefulness(
        sample_report,
        expected_keywords=["imagepullbackoff", "manifest", "tag", "pull"],
        expected_cmd_substring="kubectl",
    )
    assert scores["response_correctness"] == 1.0
    assert scores["diagnostic_usefulness"] == 1.0


def test_fastapi_endpoints() -> None:
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    eval_resp = client.get("/api/v1/evaluate/offline")
    assert eval_resp.status_code == 200
    assert eval_resp.json()["kb_top1_accuracy"] == 1.0

    # Memory CRUD endpoints
    pref_resp = client.post(
        "/api/v1/memory/api_test_user/preferences",
        json={"key": "env", "value": "Kubernetes"},
    )
    assert pref_resp.status_code == 200
    mem_resp = client.get("/api/v1/memory/api_test_user")
    assert mem_resp.json()["preferences"]["env"] == "Kubernetes"
    del_resp = client.delete("/api/v1/memory/api_test_user")
    assert del_resp.status_code == 200

    # Human approval gate endpoint
    ticket = GLOBAL_APPROVAL_GATE.create_request("Restart nginx", ["sudo systemctl restart nginx"])
    resolve_resp = client.post(
        f"/api/v1/approvals/{ticket['approval_id']}",
        json={"approved": True, "reviewer_note": "Verified syntax with nginx -t first"},
    )
    assert resolve_resp.status_code == 200
    assert resolve_resp.json()["status"] == "approved"
