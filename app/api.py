"""FastAPI backend exposing REST endpoints for all Multimodal ADK Agents, Memory, and Approval Gates."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from agents.audio_agent import analyze_audio
from agents.document_agent import analyze_document
from agents.lab_assistant import SUPPORTED_LAB_ENVIRONMENTS, diagnose_lab_issue
from agents.root_agent import run_multi_agent_request
from agents.vision_agent import analyze_image
from core.config import get_settings
from core.cost_tracker import GLOBAL_COST_TRACKER
from core.logging_utils import configure_logging
from core.safety import GLOBAL_APPROVAL_GATE, ValidationError
from evaluation.evaluator import evaluate_offline_capabilities
from memory.memory_manager import GLOBAL_MEMORY

configure_logging()

app = FastAPI(
    title="Multimodal AI Agents API (Gemini & Google ADK)",
    description="Backend API for Building Agents with Eyes and Ears Workshop",
    version="1.0.0",
)


class ApprovalDecisionPayload(BaseModel):
    approved: bool
    reviewer_note: str = ""


class PreferencePayload(BaseModel):
    key: str
    value: str


def _translate_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ValidationError):
        return HTTPException(status_code=400, detail=str(exc))
    msg = str(exc)
    if "GEMINI_API_KEY is not configured" in msg:
        return HTTPException(status_code=503, detail=msg)
    if "quota" in msg.lower() or "rate limit" in msg.lower():
        return HTTPException(status_code=429, detail=msg)
    return HTTPException(status_code=500, detail=f"Agent execution failed: {msg}")


@app.get("/health")
def health_check() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "api_key_configured": settings.has_api_key,
        "models": {
            "default": settings.default_model,
            "lite": settings.lite_model,
            "reasoning": settings.reasoning_model,
            "live": settings.live_model,
        },
        "supported_lab_environments": list(SUPPORTED_LAB_ENVIRONMENTS),
        "telemetry": GLOBAL_COST_TRACKER.summary(),
    }


@app.post("/api/v1/vision/analyze")
async def vision_analyze_endpoint(
    file: UploadFile = File(...),
    prompt: str = Form("Analyze this screenshot, identify any error, and recommend safe diagnostic commands."),
    user_id: str = Form("api_user"),
    session_id: str = Form("api_vision_session"),
) -> dict[str, Any]:
    try:
        raw = await file.read()
        result, trace = analyze_image(
            image_bytes=raw,
            filename=file.filename or "upload.png",
            prompt=prompt,
            user_id=user_id,
            session_id=session_id,
        )
        return {"result": result.model_dump(), "trace": trace.model_dump()}
    except Exception as exc:
        raise _translate_error(exc) from exc


@app.post("/api/v1/audio/analyze")
async def audio_analyze_endpoint(
    file: UploadFile = File(...),
    prompt: str = Form("Transcribe this audio, extract technical details, and answer any spoken question."),
    user_id: str = Form("api_user"),
    session_id: str = Form("api_audio_session"),
) -> dict[str, Any]:
    try:
        raw = await file.read()
        result, trace = analyze_audio(
            audio_bytes=raw,
            filename=file.filename or "upload.wav",
            prompt=prompt,
            user_id=user_id,
            session_id=session_id,
        )
        return {"result": result.model_dump(), "trace": trace.model_dump()}
    except Exception as exc:
        raise _translate_error(exc) from exc


@app.post("/api/v1/document/analyze")
async def document_analyze_endpoint(
    file: UploadFile = File(...),
    question: str = Form("Summarize this document and extract critical configuration values and errors."),
    user_id: str = Form("api_user"),
    session_id: str = Form("api_doc_session"),
) -> dict[str, Any]:
    try:
        raw = await file.read()
        result, trace = analyze_document(
            doc_bytes=raw,
            filename=file.filename or "document.pdf",
            question=question,
            user_id=user_id,
            session_id=session_id,
        )
        return {"result": result.model_dump(), "trace": trace.model_dump()}
    except Exception as exc:
        raise _translate_error(exc) from exc


@app.post("/api/v1/multi-agent/run")
async def multi_agent_endpoint(
    prompt: str = Form(...),
    user_id: str = Form("api_user"),
    session_id: str = Form("api_multi_session"),
    image: UploadFile | None = File(None),
    audio: UploadFile | None = File(None),
    document: UploadFile | None = File(None),
) -> dict[str, Any]:
    try:
        img_tuple = (await image.read(), image.filename or "image.png") if image else None
        aud_tuple = (await audio.read(), audio.filename or "audio.wav") if audio else None
        doc_tuple = (await document.read(), document.filename or "doc.pdf") if document else None

        response_text, trace = run_multi_agent_request(
            prompt=prompt,
            image_upload=img_tuple,
            audio_upload=aud_tuple,
            document_upload=doc_tuple,
            user_id=user_id,
            session_id=session_id,
        )
        return {"response": response_text, "trace": trace.model_dump()}
    except Exception as exc:
        raise _translate_error(exc) from exc


@app.post("/api/v1/lab-assistant/diagnose")
async def lab_assistant_endpoint(
    environment: str = Form("Kubernetes"),
    student_notes: str = Form(""),
    user_id: str = Form("api_student"),
    session_id: str = Form("api_lab_session"),
    screenshot: UploadFile | None = File(None),
) -> dict[str, Any]:
    try:
        img_bytes = await screenshot.read() if screenshot else None
        img_name = (screenshot.filename or "lab.png") if screenshot else "lab.png"
        report, trace = diagnose_lab_issue(
            image_bytes=img_bytes,
            filename=img_name,
            environment=environment,
            student_notes=student_notes,
            user_id=user_id,
            session_id=session_id,
        )
        return {"report": report.model_dump(), "trace": trace.model_dump()}
    except Exception as exc:
        raise _translate_error(exc) from exc


@app.post("/api/v1/approvals/{approval_id}")
def resolve_approval_endpoint(approval_id: str, payload: ApprovalDecisionPayload) -> dict[str, Any]:
    try:
        return GLOBAL_APPROVAL_GATE.resolve(
            approval_id=approval_id,
            approved=payload.approved,
            reviewer_note=payload.reviewer_note,
        )
    except Exception as exc:
        raise _translate_error(exc) from exc


@app.get("/api/v1/memory/{user_id}")
def get_user_memory_endpoint(user_id: str) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "preferences": GLOBAL_MEMORY.long_term.get_preferences(user_id),
        "past_incidents": GLOBAL_MEMORY.long_term.search_incidents(user_id=user_id, limit=20),
    }


@app.post("/api/v1/memory/{user_id}/preferences")
def set_user_preference_endpoint(user_id: str, payload: PreferencePayload) -> dict[str, Any]:
    GLOBAL_MEMORY.long_term.set_preference(user_id=user_id, key=payload.key, value=payload.value)
    return {"status": "saved", "preferences": GLOBAL_MEMORY.long_term.get_preferences(user_id)}


@app.delete("/api/v1/memory/{user_id}")
def delete_user_memory_endpoint(user_id: str) -> dict[str, Any]:
    deleted = GLOBAL_MEMORY.long_term.clear_user_data(user_id)
    return {"status": "cleared", **deleted}


@app.get("/api/v1/evaluate/offline")
def offline_evaluation_endpoint() -> dict[str, Any]:
    return evaluate_offline_capabilities()
