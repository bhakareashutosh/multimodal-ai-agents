"""Cost tracking, response caching, and exponential backoff retry utilities."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from dataclasses import dataclass, field
import hashlib
import logging
import random
import threading
import time
from typing import Any, Awaitable, Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Approximate educational pricing per 1,000,000 tokens (USD) for cost-control visibility.
MODEL_PRICING_PER_1M_USD: dict[str, tuple[float, float]] = {
    "gemini-3.8-flash": (0.15, 0.60),
    "gemini-3.5-flash-lite": (0.075, 0.30),
    "gemini-3.1-flash-lite": (0.05, 0.20),
    "gemini-4-argon": (1.25, 5.00),
    "gemini-3.8-live": (0.35, 1.40),
    "gemini-3.5-transcribe": (0.10, 0.40),
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Compute approximate USD cost from input/output token counts."""
    in_rate, out_rate = MODEL_PRICING_PER_1M_USD.get(model, (0.15, 0.60))
    cost = (max(0, input_tokens) / 1_000_000.0) * in_rate + (
        max(0, output_tokens) / 1_000_000.0
    ) * out_rate
    return round(cost, 8)


def estimate_tokens_fallback(text: str = "", binary_bytes: int = 0) -> int:
    """Approximate token count (~4 chars/token + ~258 tokens per image/media chunk) when metadata is absent."""
    text_tokens = max(1, len(text) // 4) if text else 0
    media_tokens = 258 if binary_bytes > 0 else 0
    if binary_bytes > 250_000:
        media_tokens += (binary_bytes // 250_000) * 128
    return text_tokens + media_tokens


@dataclass
class UsageRecord:
    """Single API invocation telemetry record."""

    timestamp: float
    agent_name: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    estimated_cost_usd: float
    cached: bool = False


class CostTracker:
    """Thread-safe tracker of token usage, latency, and estimated spend across a session."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: list[UsageRecord] = []

    def record(
        self,
        agent_name: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        latency_ms: float,
        cached: bool = False,
    ) -> UsageRecord:
        cost = 0.0 if cached else estimate_cost_usd(model, input_tokens, output_tokens)
        entry = UsageRecord(
            timestamp=time.time(),
            agent_name=agent_name,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=round(latency_ms, 2),
            estimated_cost_usd=cost,
            cached=cached,
        )
        with self._lock:
            self._records.append(entry)
        logger.info(
            "Telemetry | agent=%s model=%s in_tokens=%d out_tokens=%d latency_ms=%.1f cost_usd=%.6f cached=%s",
            agent_name,
            model,
            input_tokens,
            output_tokens,
            latency_ms,
            cost,
            cached,
        )
        return entry

    def summary(self) -> dict[str, Any]:
        with self._lock:
            records = list(self._records)
        total_in = sum(r.input_tokens for r in records)
        total_out = sum(r.output_tokens for r in records)
        total_cost = round(sum(r.estimated_cost_usd for r in records), 6)
        cache_hits = sum(1 for r in records if r.cached)
        avg_latency = (
            round(sum(r.latency_ms for r in records) / len(records), 2)
            if records
            else 0.0
        )
        return {
            "total_requests": len(records),
            "cache_hits": cache_hits,
            "total_input_tokens": total_in,
            "total_output_tokens": total_out,
            "total_estimated_cost_usd": total_cost,
            "average_latency_ms": avg_latency,
            "records": [
                {
                    "agent_name": r.agent_name,
                    "model": r.model,
                    "input_tokens": r.input_tokens,
                    "output_tokens": r.output_tokens,
                    "latency_ms": r.latency_ms,
                    "estimated_cost_usd": r.estimated_cost_usd,
                    "cached": r.cached,
                }
                for r in records[-50:]
            ],
        }

    def reset(self) -> None:
        with self._lock:
            self._records.clear()


class ResponseCache:
    """Bounded SHA-256 content cache to avoid redundant multimodal model calls."""

    def __init__(self, max_entries: int = 128) -> None:
        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._store: OrderedDict[str, Any] = OrderedDict()

    @staticmethod
    def make_key(namespace: str, model: str, prompt: str, payload: bytes | None = None) -> str:
        hasher = hashlib.sha256()
        hasher.update(namespace.encode("utf-8"))
        hasher.update(b"|")
        hasher.update(model.encode("utf-8"))
        hasher.update(b"|")
        hasher.update(prompt.encode("utf-8"))
        if payload:
            hasher.update(b"|")
            hasher.update(payload)
        return hasher.hexdigest()

    def get(self, key: str) -> Any | None:
        with self._lock:
            if key not in self._store:
                return None
            self._store.move_to_end(key)
            return self._store[key]

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._store[key] = value
            self._store.move_to_end(key)
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


GLOBAL_COST_TRACKER = CostTracker()
GLOBAL_RESPONSE_CACHE = ResponseCache()


def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    retryable_markers = (
        "429",
        "resource_exhausted",
        "quota",
        "rate limit",
        "too many requests",
        "503",
        "unavailable",
        "deadline exceeded",
        "connection reset",
        "timed out",
    )
    return any(marker in msg for marker in retryable_markers)


async def run_with_retry_async(
    func: Callable[[], Awaitable[T]],
    max_retries: int = 3,
    base_delay: float = 1.5,
    operation_name: str = "gemini_call",
) -> T:
    """Execute an async callable with exponential backoff + jitter on rate-limit/transient errors."""
    attempt = 0
    while True:
        try:
            return await func()
        except Exception as exc:
            if attempt >= max_retries or not _is_retryable_error(exc):
                if "429" in str(exc) or "quota" in str(exc).lower() or "resource_exhausted" in str(exc).lower():
                    raise RuntimeError(
                        f"Gemini API quota or rate limit exceeded during '{operation_name}'. "
                        "Wait a moment, switch to `gemini-3.5-flash-lite`, or check your AI Studio quota."
                    ) from exc
                raise
            attempt += 1
            sleep_s = base_delay * (2 ** (attempt - 1)) + random.uniform(0.05, 0.35)
            logger.warning(
                "Transient API error in %s (attempt %d/%d): %s — retrying in %.2fs",
                operation_name,
                attempt,
                max_retries,
                exc,
                sleep_s,
            )
            await asyncio.sleep(sleep_s)


def run_with_retry_sync(
    func: Callable[[], T],
    max_retries: int = 3,
    base_delay: float = 1.5,
    operation_name: str = "gemini_call",
) -> T:
    """Execute a synchronous callable with exponential backoff + jitter."""
    attempt = 0
    while True:
        try:
            return func()
        except Exception as exc:
            if attempt >= max_retries or not _is_retryable_error(exc):
                if "429" in str(exc) or "quota" in str(exc).lower() or "resource_exhausted" in str(exc).lower():
                    raise RuntimeError(
                        f"Gemini API quota or rate limit exceeded during '{operation_name}'. "
                        "Wait a moment, switch to `gemini-3.5-flash-lite`, or check your AI Studio quota."
                    ) from exc
                raise
            attempt += 1
            sleep_s = base_delay * (2 ** (attempt - 1)) + random.uniform(0.05, 0.35)
            logger.warning(
                "Transient API error in %s (attempt %d/%d): %s — retrying in %.2fs",
                operation_name,
                attempt,
                max_retries,
                exc,
                sleep_s,
            )
            time.sleep(sleep_s)
