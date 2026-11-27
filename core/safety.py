"""Security & safety guardrails: file validation, upload limits, command safety, and human approval."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import PurePath
import re
import uuid

from core.config import get_settings


class ValidationError(ValueError):
    """Raised when user text, uploaded media, or requested actions violate safety policy."""


ALLOWED_IMAGE_MIMES: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}

ALLOWED_AUDIO_MIMES: dict[str, str] = {
    ".wav": "audio/wav",
    ".mp3": "audio/mp3",
    ".ogg": "audio/ogg",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
}

ALLOWED_DOCUMENT_MIMES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".log": "text/plain",
    ".yaml": "text/plain",
    ".yml": "text/plain",
    ".json": "application/json",
    ".conf": "text/plain",
}

# Patterns indicating state-mutating or destructive CLI operations
_DESTRUCTIVE_COMMAND_PATTERNS = [
    re.compile(r"\brm\s+(-[rRfF]+\s+|.*--no-preserve-root)"),
    re.compile(r"\b(mkfs|fdisk|parted|wipefs|shred)\b"),
    re.compile(r"\bdd\s+if="),
    re.compile(r"\b(shutdown|reboot|poweroff|init\s+[06])\b"),
    re.compile(r"\bchmod\s+(-R\s+)?777\b"),
    re.compile(r":\(\)\s*\{\s*:\|:&\s*\};:"),  # fork bomb
    re.compile(r"\bkubectl\s+(delete|drain|cordon|taint|replace\s+--force)\b"),
    re.compile(r"\boc\s+(delete|adm\s+drain|adm\s+prune)\b"),
    re.compile(r"\bdocker\s+(rm\s+-f|rmi\s+-f|system\s+prune|volume\s+rm|kill)\b"),
    re.compile(r"\bsystemctl\s+(stop|disable|mask|kill)\b"),
    re.compile(r"\bkill\s+-9\b"),
]

_MUTATING_COMMAND_PATTERNS = [
    re.compile(r"\bkubectl\s+(apply|patch|scale|rollout\s+restart|set\s+image|edit)\b"),
    re.compile(r"\boc\s+(apply|patch|scale|rollout)\b"),
    re.compile(r"\bdocker\s+(restart|start|stop|run|pull)\b"),
    re.compile(r"\bsystemctl\s+(restart|reload|start|enable)\b"),
    re.compile(r"\bnginx\s+-s\s+reload\b"),
    re.compile(r"\b(apt|apt-get|yum|dnf|apk)\s+(install|remove|purge|upgrade)\b"),
]


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal components and unsafe characters from an uploaded filename."""
    if not filename or not filename.strip():
        raise ValidationError("Uploaded file must have a non-empty filename.")
    base = PurePath(filename.replace("\\", "/")).name
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]", "_", base).strip(" .")
    if not cleaned or cleaned in {".", ".."}:
        raise ValidationError("Invalid filename after sanitization.")
    return cleaned


def validate_prompt_input(text: str, max_chars: int = 16_000) -> str:
    """Validate text prompt input for null bytes, emptiness, and length bounds."""
    if text is None:
        raise ValidationError("Input prompt cannot be None.")
    if "\x00" in text:
        raise ValidationError("Input contains invalid null bytes.")
    stripped = text.strip()
    if not stripped:
        raise ValidationError("Input prompt cannot be empty.")
    if len(stripped) > max_chars:
        raise ValidationError(
            f"Input prompt exceeds maximum allowed length ({len(stripped)} > {max_chars} chars)."
        )
    return stripped


def _verify_magic_bytes(data: bytes, ext: str) -> None:
    """Verify binary file header magic bytes match the claimed extension to block spoofed uploads."""
    if ext == ".png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValidationError("File header does not match PNG magic bytes.")
    if ext in {".jpg", ".jpeg"} and not data.startswith(b"\xff\xd8\xff"):
        raise ValidationError("File header does not match JPEG magic bytes.")
    if ext == ".gif" and not (data.startswith(b"GIF87a") or data.startswith(b"GIF89a")):
        raise ValidationError("File header does not match GIF magic bytes.")
    if ext == ".webp" and not (len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        raise ValidationError("File header does not match WEBP magic bytes.")
    if ext == ".pdf" and not data.lstrip()[:5].startswith(b"%PDF-"):
        raise ValidationError("File header does not match PDF signature (%PDF-).")
    if ext == ".wav" and not (len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE"):
        raise ValidationError("File header does not match RIFF/WAVE audio signature.")
    if ext == ".ogg" and not data.startswith(b"OggS"):
        raise ValidationError("File header does not match Ogg container signature.")
    if ext == ".flac" and not data.startswith(b"fLaC"):
        raise ValidationError("File header does not match FLAC audio signature.")
    if ext == ".mp3":
        if not (
            data.startswith(b"ID3")
            or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0)
        ):
            raise ValidationError("File header does not match MP3 frame/ID3 signature.")
    if ext in {".txt", ".md", ".log", ".yaml", ".yml", ".json", ".conf"}:
        if b"\x00" in data[:4096]:
            raise ValidationError("Text document appears to contain binary null bytes.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationError("Text document must be valid UTF-8.") from exc


def validate_upload(
    data: bytes,
    filename: str,
    category: str,
    max_mb_override: float | None = None,
) -> tuple[str, str]:
    """Validate uploaded bytes by extension, size limit, and magic header bytes.

    Returns:
        Tuple of (sanitized_filename, canonical_mime_type).
    """
    settings = get_settings()
    safe_name = sanitize_filename(filename)
    ext = os.path.splitext(safe_name)[1].lower()

    if category == "image":
        allowed = ALLOWED_IMAGE_MIMES
        max_mb = max_mb_override if max_mb_override is not None else settings.max_image_upload_mb
    elif category == "audio":
        allowed = ALLOWED_AUDIO_MIMES
        max_mb = max_mb_override if max_mb_override is not None else settings.max_audio_upload_mb
    elif category == "document":
        allowed = ALLOWED_DOCUMENT_MIMES
        max_mb = max_mb_override if max_mb_override is not None else settings.max_document_upload_mb
    else:
        raise ValidationError(f"Unknown upload category: {category}")

    if ext not in allowed:
        supported = ", ".join(sorted(allowed.keys()))
        raise ValidationError(
            f"Unsupported {category} file extension '{ext or '(none)'}'. Supported: {supported}"
        )

    if not data:
        raise ValidationError(f"Uploaded {category} file '{safe_name}' is empty (0 bytes).")

    size_mb = len(data) / (1024 * 1024)
    if size_mb > max_mb:
        raise ValidationError(
            f"Uploaded {category} file '{safe_name}' is {size_mb:.2f} MB, exceeding limit of {max_mb:.1f} MB."
        )

    _verify_magic_bytes(data, ext)
    return safe_name, allowed[ext]


@dataclass
class CommandSafetyAssessment:
    """Classification of a recommended CLI command."""

    command: str
    risk_level: str  # "safe_readonly" | "mutating_requires_approval" | "destructive_blocked"
    read_only: bool
    requires_approval: bool
    reason: str


def classify_command_safety(command: str) -> CommandSafetyAssessment:
    """Classify a CLI command without ever executing it on the host."""
    cmd = (command or "").strip()
    for pat in _DESTRUCTIVE_COMMAND_PATTERNS:
        if pat.search(cmd):
            return CommandSafetyAssessment(
                command=cmd,
                risk_level="destructive_blocked",
                read_only=False,
                requires_approval=True,
                reason="Command deletes resources, stops critical daemons, or modifies block devices. Requires explicit human review and approval.",
            )
    for pat in _MUTATING_COMMAND_PATTERNS:
        if pat.search(cmd):
            return CommandSafetyAssessment(
                command=cmd,
                risk_level="mutating_requires_approval",
                read_only=False,
                requires_approval=True,
                reason="Command modifies service, container, or cluster state. Requires explicit human approval before execution.",
            )
    return CommandSafetyAssessment(
        command=cmd,
        risk_level="safe_readonly",
        read_only=True,
        requires_approval=False,
        reason="Read-only inspection command; safe to run manually in your lab terminal.",
    )


class HumanApprovalGate:
    """In-memory gate ensuring state-changing remediation actions require explicit human approval."""

    def __init__(self) -> None:
        self._requests: dict[str, dict[str, object]] = {}

    def create_request(self, action_summary: str, commands: list[str]) -> dict[str, object]:
        request_id = f"approval-{uuid.uuid4().hex[:10]}"
        entry: dict[str, object] = {
            "approval_id": request_id,
            "action_summary": action_summary,
            "commands": commands,
            "status": "pending",
        }
        self._requests[request_id] = entry
        return dict(entry)

    def resolve(self, approval_id: str, approved: bool, reviewer_note: str = "") -> dict[str, object]:
        if approval_id not in self._requests:
            raise ValidationError(f"Unknown approval request ID: {approval_id}")
        entry = self._requests[approval_id]
        entry["status"] = "approved" if approved else "rejected"
        entry["reviewer_note"] = reviewer_note.strip()
        return dict(entry)

    def get(self, approval_id: str) -> dict[str, object] | None:
        entry = self._requests.get(approval_id)
        return dict(entry) if entry else None


GLOBAL_APPROVAL_GATE = HumanApprovalGate()
