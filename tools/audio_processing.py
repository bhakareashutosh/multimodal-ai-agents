"""Audio validation, metadata inspection, and PCM conversion utilities for Gemini & Live API."""

from __future__ import annotations

import array
import io
from pathlib import Path
import struct
from typing import Any
import wave

from core.config import PROJECT_ROOT
from core.safety import ValidationError, validate_upload


def preprocess_audio_bytes(
    audio_bytes: bytes,
    filename: str = "audio.wav",
) -> tuple[bytes, str, dict[str, Any]]:
    """Validate uploaded audio bytes and extract duration/sample-rate metadata when possible.

    Args:
        audio_bytes: Raw audio bytes.
        filename: Original filename used for extension validation.

    Returns:
        Tuple of (audio_bytes, mime_type, metadata_dict).
    """
    safe_name, mime_type = validate_upload(audio_bytes, filename, category="audio")
    meta: dict[str, Any] = {
        "filename": safe_name,
        "mime_type": mime_type,
        "size_bytes": len(audio_bytes),
    }

    if mime_type == "audio/wav":
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                channels = wf.getnchannels()
                sample_width = wf.getsampwidth()
                frame_rate = wf.getframerate()
                n_frames = wf.getnframes()
                duration_s = round(n_frames / float(frame_rate), 2) if frame_rate else 0.0
                meta.update(
                    {
                        "channels": channels,
                        "sample_width_bytes": sample_width,
                        "sample_rate_hz": frame_rate,
                        "duration_seconds": duration_s,
                        "estimated_audio_tokens": max(32, int(duration_s * 32)),
                    }
                )
        except wave.Error as exc:
            raise ValidationError(f"Corrupted or unsupported WAV file '{safe_name}': {exc}") from exc
    else:
        # Approximate duration (~16 KB/s for compressed audio) for cost estimation
        approx_seconds = max(1.0, round(len(audio_bytes) / 16_000.0, 2))
        meta.update(
            {
                "duration_seconds_approx": approx_seconds,
                "estimated_audio_tokens": max(32, int(approx_seconds * 32)),
            }
        )

    return audio_bytes, mime_type, meta


def convert_wav_to_pcm16_16khz(wav_bytes: bytes) -> bytes:
    """Convert a standard PCM WAV file into 16-bit mono 16kHz little-endian PCM for Gemini Live API."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        raw_frames = wf.readframes(wf.getnframes())

    if sampwidth == 2:
        samples = array.array("h")
        samples.frombytes(raw_frames)
    elif sampwidth == 1:
        samples = array.array("h", [((b - 128) << 8) for b in raw_frames])
    else:
        raise ValidationError(f"Unsupported WAV sample width ({sampwidth} bytes); use 16-bit PCM WAV.")

    # Downmix stereo/multi-channel to mono
    if channels > 1:
        mono = array.array(
            "h",
            [
                int(sum(samples[i : i + channels]) / channels)
                for i in range(0, len(samples) - channels + 1, channels)
            ],
        )
    else:
        mono = samples

    # Resample linearly to 16000 Hz if needed
    target_rate = 16000
    if framerate != target_rate and len(mono) > 1:
        ratio = framerate / float(target_rate)
        out_len = max(1, int(len(mono) / ratio))
        resampled = array.array("h", [0] * out_len)
        for idx in range(out_len):
            src_pos = idx * ratio
            left = int(src_pos)
            right = min(left + 1, len(mono) - 1)
            frac = src_pos - left
            val = int(mono[left] * (1.0 - frac) + mono[right] * frac)
            resampled[idx] = max(-32768, min(32767, val))
        mono = resampled

    return struct.pack(f"<{len(mono)}h", *mono)


def wrap_pcm24k_as_wav(pcm_bytes: bytes, sample_rate: int = 24000) -> bytes:
    """Wrap raw 16-bit mono PCM bytes from Gemini Live API into a browser-playable WAV file."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def inspect_audio_metadata(audio_name: str) -> dict[str, Any]:
    """Inspect duration, sample rate, and token estimate of an audio file in sample_data/audio.

    Args:
        audio_name: Filename inside sample_data/audio (e.g., 'spoken_incident_question.wav').

    Returns:
        Dictionary of audio format details and estimated token usage.
    """
    audio_dir = (PROJECT_ROOT / "sample_data" / "audio").resolve()
    candidate = (audio_dir / Path(audio_name).name).resolve()
    if candidate.parent != audio_dir or not candidate.exists():
        return {
            "status": "not_found",
            "message": f"Audio file '{audio_name}' was not found in sample_data/audio.",
        }
    _, _, meta = preprocess_audio_bytes(candidate.read_bytes(), candidate.name)
    meta["status"] = "ok"
    return meta
