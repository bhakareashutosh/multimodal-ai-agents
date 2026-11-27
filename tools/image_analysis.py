"""Image validation, token-saving downscaling, and metadata inspection tools."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from PIL import Image

from core.config import PROJECT_ROOT, get_settings
from core.safety import ValidationError, validate_upload


def preprocess_image_bytes(
    image_bytes: bytes,
    filename: str = "upload.png",
    max_dimension: int | None = None,
) -> tuple[bytes, str, dict[str, Any]]:
    """Validate an uploaded image and downscale if needed to optimize Gemini vision token usage.

    Args:
        image_bytes: Raw uploaded image bytes.
        filename: Original filename used for extension validation.
        max_dimension: Maximum width or height in pixels; defaults to MAX_IMAGE_DIMENSION.

    Returns:
        Tuple of (optimized_bytes, mime_type, metadata_dict).
    """
    safe_name, mime_type = validate_upload(image_bytes, filename, category="image")
    settings = get_settings()
    limit_px = max_dimension if max_dimension is not None else settings.max_image_dimension

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            orig_width, orig_height = img.size
            orig_format = (img.format or "PNG").upper()
            resized = False

            working = img.copy()
            if max(orig_width, orig_height) > limit_px:
                working.thumbnail((limit_px, limit_px), Image.Resampling.LANCZOS)
                resized = True

            out_buf = io.BytesIO()
            if orig_format in {"JPEG", "JPG"}:
                if working.mode not in {"RGB", "L"}:
                    working = working.convert("RGB")
                working.save(out_buf, format="JPEG", quality=88, optimize=True)
                final_mime = "image/jpeg"
            elif orig_format == "WEBP":
                working.save(out_buf, format="WEBP", quality=88)
                final_mime = "image/webp"
            else:
                working.save(out_buf, format="PNG", optimize=True)
                final_mime = "image/png"

            final_bytes = out_buf.getvalue() if resized else image_bytes
            final_mime = final_mime if resized else mime_type
            new_width, new_height = working.size
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(f"Failed to decode image '{safe_name}': {exc}") from exc

    metadata = {
        "filename": safe_name,
        "mime_type": final_mime,
        "original_dimensions": f"{orig_width}x{orig_height}",
        "processed_dimensions": f"{new_width}x{new_height}",
        "resized_for_cost_optimization": resized,
        "original_bytes": len(image_bytes),
        "processed_bytes": len(final_bytes),
        "estimated_vision_tokens": 258 if max(new_width, new_height) <= 768 else 516,
    }
    return final_bytes, final_mime, metadata


def inspect_image_metadata(image_name: str) -> dict[str, Any]:
    """Inspect dimensions, format, and token estimate of a screenshot inside sample_data/screenshots.

    Args:
        image_name: Filename of the sample screenshot (e.g., 'k8s_imagepullbackoff.png').

    Returns:
        Dictionary containing image dimensions, MIME type, and estimated token usage.
    """
    screenshots_dir = (PROJECT_ROOT / "sample_data" / "screenshots").resolve()
    candidate = (screenshots_dir / Path(image_name).name).resolve()
    if candidate.parent != screenshots_dir or not candidate.exists():
        return {
            "status": "not_found",
            "message": f"Screenshot '{image_name}' was not found in sample_data/screenshots.",
        }

    raw = candidate.read_bytes()
    _, _, meta = preprocess_image_bytes(raw, candidate.name)
    meta["status"] = "ok"
    return meta
