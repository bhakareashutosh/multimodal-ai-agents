"""Persistence, session context, and secret-redaction tests for the Memory layer."""

from __future__ import annotations

from pathlib import Path

from core.logging_utils import redact_secrets
from memory.memory_manager import MemoryManager


def test_short_term_memory_and_secret_redaction(isolated_memory: MemoryManager) -> None:
    session_id = "sess_alpha"
    isolated_memory.short_term.add_turn(
        session_id=session_id,
        role="user",
        content="My key is AIzaSyDummySecretKeyValue1234567890 and pod is crashing",
        modality="text",
    )
    isolated_memory.short_term.update_state(session_id, environment="Kubernetes", current_error="CrashLoopBackOff")

    history = isolated_memory.short_term.get_history(session_id)
    assert len(history) == 1
    assert "AIzaSyDummySecretKeyValue" not in history[0]["content"]
    assert "AIza[REDACTED]" in history[0]["content"]

    state = isolated_memory.short_term.get_state(session_id)
    assert state["environment"] == "Kubernetes"


def test_sqlite_long_term_persistence_across_instances(tmp_path: Path) -> None:
    db_path = tmp_path / "persistent.db"

    mgr1 = MemoryManager(db_path=db_path)
    mgr1.long_term.set_preference("student_42", "cluster_platform", "OpenShift")
    mgr1.long_term.set_preference("student_42", "skill_level", "beginner")
    inc_id = mgr1.long_term.record_incident(
        user_id="student_42",
        session_id="lab_01",
        environment="OpenShift",
        error_signature="ImagePullBackOff on payment-api",
        problem_summary="Pod failed to pull ghcr.io/acme-lab/payment-api:v2.4.9-typo",
        root_cause="Typo in container image tag",
        resolution_summary="Updated deployment image tag to v2.4.9",
    )
    assert inc_id >= 1
    mgr1.short_term.add_turn("lab_01", "user", "Diagnose ImagePullBackOff")
    mgr1.persist_session("student_42", "lab_01")

    # Re-open a brand new MemoryManager pointing to the same SQLite file
    mgr2 = MemoryManager(db_path=db_path)
    prefs = mgr2.long_term.get_preferences("student_42")
    assert prefs == {"cluster_platform": "OpenShift", "skill_level": "beginner"}

    hits = mgr2.long_term.search_incidents(query="ImagePullBackOff payment", user_id="student_42")
    assert len(hits) == 1
    assert hits[0]["root_cause"] == "Typo in container image tag"

    snapshot = mgr2.long_term.load_session_snapshot("lab_01")
    assert snapshot is not None
    assert len(snapshot["messages"]) == 1

    context_block = mgr2.build_context_summary("student_42", "lab_02", query="ImagePullBackOff", environment="OpenShift")
    assert "OpenShift" in context_block
    assert "Typo in container image tag" in context_block

    wiped = mgr2.long_term.clear_user_data("student_42")
    assert wiped["preferences_deleted"] == 2
    assert wiped["incidents_deleted"] == 1
    assert mgr2.long_term.get_preferences("student_42") == {}


def test_log_redaction_patterns() -> None:
    dirty = "Connecting with GEMINI_API_KEY=my_super_secret_token_998877 and AIzaSyAbCdEfGhIjKlMnOpQrStUvWxYz1234"
    clean = redact_secrets(dirty)
    assert "my_super_secret_token_998877" not in clean
    assert "AIzaSyAbCdEfGhIjKlMnOpQrStUvWxYz1234" not in clean
