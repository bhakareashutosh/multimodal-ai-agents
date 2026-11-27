"""Shared Google ADK Runner execution engine with telemetry, caching, loop limits, and retries."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import re
import time
from typing import Any, Type, TypeVar
import uuid

from google.adk.agents import BaseAgent
from google.adk.runners import RunConfig, Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import BaseNode
from google.genai import types
from pydantic import BaseModel

from core.config import get_settings
from core.cost_tracker import (
    GLOBAL_COST_TRACKER,
    GLOBAL_RESPONSE_CACHE,
    estimate_cost_usd,
    estimate_tokens_fallback,
    run_with_retry_async,
)
from core.schemas import AgentExecutionTrace

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)

APP_NAME = "multimodal_ai_workshop"
GLOBAL_ADK_SESSION_SERVICE = InMemorySessionService()


def _strip_json_fences(raw_text: str) -> str:
    cleaned = (raw_text or "").strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def parse_structured_output(raw_text: str, schema_cls: Type[SchemaT]) -> SchemaT:
    """Validate JSON text emitted by an ADK structured-output agent into a Pydantic model."""
    cleaned = _strip_json_fences(raw_text)
    try:
        return schema_cls.model_validate_json(cleaned)
    except Exception:
        # Attempt to locate outermost JSON object if prefix/suffix commentary exists
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return schema_cls.model_validate_json(cleaned[start : end + 1])
        raise


async def _ensure_adk_session(
    session_service: InMemorySessionService,
    app_name: str,
    user_id: str,
    session_id: str,
    initial_state: dict[str, Any] | None = None,
) -> None:
    existing = await session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )
    if existing is None:
        await session_service.create_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_id,
            state=initial_state or {},
        )


async def execute_adk_agent_async(
    agent: BaseAgent | BaseNode,
    prompt_text: str,
    media_parts: list[types.Part] | None = None,
    user_id: str = "workshop_user",
    session_id: str | None = None,
    state_delta: dict[str, Any] | None = None,
    schema_cls: Type[SchemaT] | None = None,
    model_hint: str | None = None,
    enable_cache: bool | None = None,
    cache_payload: bytes | None = None,
    session_service: InMemorySessionService | None = None,
) -> tuple[str, SchemaT | None, AgentExecutionTrace]:
    """Execute a Google ADK agent or multi-agent workflow asynchronously with full observability."""
    settings = get_settings()
    settings.require_api_key()

    use_cache = settings.enable_response_cache if enable_cache is None else enable_cache
    resolved_model = model_hint or getattr(agent, "model", None) or settings.default_model
    resolved_model_str = str(resolved_model)
    request_id = f"req-{uuid.uuid4().hex[:10]}"

    cache_key = ""
    if use_cache:
        cache_key = GLOBAL_RESPONSE_CACHE.make_key(
            namespace=f"{agent.name}:{schema_cls.__name__ if schema_cls else 'text'}",
            model=resolved_model_str,
            prompt=prompt_text,
            payload=cache_payload,
        )
        cached_item = GLOBAL_RESPONSE_CACHE.get(cache_key)
        if cached_item is not None:
            cached_text, cached_model_dump, cached_agents, cached_tools = cached_item
            parsed_cached = (
                schema_cls.model_validate(cached_model_dump)
                if (schema_cls and cached_model_dump is not None)
                else None
            )
            GLOBAL_COST_TRACKER.record(
                agent_name=agent.name,
                model=resolved_model_str,
                input_tokens=0,
                output_tokens=0,
                latency_ms=0.5,
                cached=True,
            )
            trace = AgentExecutionTrace(
                request_id=request_id,
                agents_involved=list(cached_agents),
                tools_called=list(cached_tools),
                model_used=resolved_model_str,
                latency_ms=0.5,
                input_tokens=0,
                output_tokens=0,
                estimated_cost_usd=0.0,
                cached=True,
            )
            return cached_text, parsed_cached, trace

    active_session_id = session_id or f"sess-{uuid.uuid4().hex[:10]}"
    svc = session_service or GLOBAL_ADK_SESSION_SERVICE
    await _ensure_adk_session(
        session_service=svc,
        app_name=APP_NAME,
        user_id=user_id,
        session_id=active_session_id,
        initial_state=state_delta,
    )

    parts: list[types.Part] = []
    if media_parts:
        parts.extend(media_parts)
    parts.append(types.Part(text=prompt_text))
    user_content = types.Content(role="user", parts=parts)

    runner_kwargs: dict[str, Any] = {
        "app_name": APP_NAME,
        "session_service": svc,
        "auto_create_session": True,
    }
    if isinstance(agent, BaseAgent):
        runner_kwargs["agent"] = agent
    else:
        runner_kwargs["node"] = agent
    runner = Runner(**runner_kwargs)
    run_config = RunConfig(max_llm_calls=settings.max_agent_steps)

    start_ts = time.perf_counter()

    async def _invoke_once() -> tuple[str, list[str], list[dict[str, Any]], int, int]:
        agents_seen: list[str] = []
        tools_invoked: list[dict[str, Any]] = []
        in_tokens = 0
        out_tokens = 0
        final_text_chunks: list[str] = []
        last_non_empty_text = ""

        async for event in runner.run_async(
            user_id=user_id,
            session_id=active_session_id,
            new_message=user_content,
            state_delta=state_delta,
            run_config=run_config,
        ):
            if event.author and event.author != "user" and event.author not in agents_seen:
                agents_seen.append(event.author)

            fn_calls = event.get_function_calls() or []
            for fc in fn_calls:
                tools_invoked.append(
                    {
                        "agent": event.author or agent.name,
                        "tool": fc.name,
                        "args": dict(fc.args) if fc.args else {},
                    }
                )

            if event.usage_metadata:
                in_tokens += int(getattr(event.usage_metadata, "prompt_token_count", 0) or 0)
                out_tokens += int(getattr(event.usage_metadata, "candidates_token_count", 0) or 0)

            if event.content and event.content.parts:
                text_pieces = [p.text for p in event.content.parts if getattr(p, "text", None)]
                if text_pieces:
                    joined = "\n".join(text_pieces).strip()
                    if joined:
                        last_non_empty_text = joined
                        if event.is_final_response():
                            final_text_chunks = [joined]

        chosen_text = "\n".join(final_text_chunks).strip() if final_text_chunks else last_non_empty_text
        return chosen_text, agents_seen, tools_invoked, in_tokens, out_tokens

    final_text, agents_involved, tools_called, in_tok, out_tok = await run_with_retry_async(
        _invoke_once,
        max_retries=settings.api_max_retries,
        base_delay=settings.api_retry_base_delay,
        operation_name=agent.name,
    )

    elapsed_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
    if in_tok == 0:
        in_tok = estimate_tokens_fallback(prompt_text, len(cache_payload) if cache_payload else 0)
    if out_tok == 0:
        out_tok = estimate_tokens_fallback(final_text, 0)

    if not agents_involved:
        agents_involved = [agent.name]

    parsed_obj: SchemaT | None = None
    if schema_cls is not None:
        parsed_obj = parse_structured_output(final_text, schema_cls)

    usage_rec = GLOBAL_COST_TRACKER.record(
        agent_name=agent.name,
        model=resolved_model_str,
        input_tokens=in_tok,
        output_tokens=out_tok,
        latency_ms=elapsed_ms,
        cached=False,
    )

    if use_cache and cache_key:
        GLOBAL_RESPONSE_CACHE.set(
            cache_key,
            (
                final_text,
                parsed_obj.model_dump() if parsed_obj is not None else None,
                agents_involved,
                tools_called,
            ),
        )

    trace = AgentExecutionTrace(
        request_id=request_id,
        agents_involved=agents_involved,
        tools_called=tools_called,
        model_used=resolved_model_str,
        latency_ms=elapsed_ms,
        input_tokens=in_tok,
        output_tokens=out_tok,
        estimated_cost_usd=usage_rec.estimated_cost_usd or estimate_cost_usd(resolved_model_str, in_tok, out_tok),
        cached=False,
    )
    return final_text, parsed_obj, trace


def execute_adk_agent(
    agent: BaseAgent | BaseNode,
    prompt_text: str,
    media_parts: list[types.Part] | None = None,
    user_id: str = "workshop_user",
    session_id: str | None = None,
    state_delta: dict[str, Any] | None = None,
    schema_cls: Type[SchemaT] | None = None,
    model_hint: str | None = None,
    enable_cache: bool | None = None,
    cache_payload: bytes | None = None,
    session_service: InMemorySessionService | None = None,
) -> tuple[str, SchemaT | None, AgentExecutionTrace]:
    """Synchronous wrapper around `execute_adk_agent_async` safe for CLI scripts, Streamlit, and tests."""
    coro_factory = lambda: execute_adk_agent_async(
        agent=agent,
        prompt_text=prompt_text,
        media_parts=media_parts,
        user_id=user_id,
        session_id=session_id,
        state_delta=state_delta,
        schema_cls=schema_cls,
        model_hint=model_hint,
        enable_cache=enable_cache,
        cache_payload=cache_payload,
        session_service=session_service,
    )
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro_factory())

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(lambda: asyncio.run(coro_factory()))
        return future.result()
