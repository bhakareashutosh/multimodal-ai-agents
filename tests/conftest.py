"""Shared pytest fixtures for isolated SQLite databases, sample multimodal files, and cache resets."""

from __future__ import annotations

from pathlib import Path
import pytest

from core.cost_tracker import GLOBAL_COST_TRACKER, GLOBAL_RESPONSE_CACHE
from memory.memory_manager import MemoryManager
from sample_data.generate_samples import generate_all_samples


@pytest.fixture(scope="session", autouse=True)
def ensure_sample_assets() -> dict[str, list[str]]:
    """Ensure synthetic PNGs, WAVs, PDF runbook, and configs exist before tests run."""
    return generate_all_samples()


@pytest.fixture()
def isolated_memory(tmp_path: Path) -> MemoryManager:
    """Return a clean MemoryManager backed by a temporary SQLite database file."""
    db_file = tmp_path / "test_memory.db"
    return MemoryManager(db_path=db_file)


@pytest.fixture(autouse=True)
def reset_caches() -> None:
    """Clear global response cache and telemetry counters between tests."""
    GLOBAL_RESPONSE_CACHE.clear()
    GLOBAL_COST_TRACKER.reset()
