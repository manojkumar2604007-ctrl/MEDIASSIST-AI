from dataclasses import dataclass
from io import BytesIO
from typing import Optional

from fastapi import status
from PIL import Image, UnidentifiedImageError

from app.core.exceptions import AppError
from app.services.storage_service import (
    MAX_FUNDUS_IMAGE_BYTES,
    validate_and_inspect_clinical_image,
)

MIN_FUNDUS_IMAGE_DIMENSION = 32
_SUPPORTED_CHANNEL_MODES = {"RGB", "RGBA", "L", "LA", "P", "CMYK", "YCbCr", "RGBX"}


@dataclass(frozen=True)
class ValidatedFundusImageData:
    ext: str
    mime_type: str
    width: int
    height: int
    original_mode: str
    rgb_image: Image.Image


def validate_fundus_bytes_for_inference(
    content: bytes,
    *,
    expected_mime_type: Optional[str] = None,
    max_bytes: int = MAX_FUNDUS_IMAGE_BYTES,
    max_pixels: int = 40_000_000,
) -> ValidatedFundusImageData:
    """Validate fundus image integrity, format, channels, dimensions, and RGB readability."""
    ext, detected_mime, width, height = validate_and_inspect_clinical_image(
        content,
        max_bytes=max_bytes,
        context_label="Fundus image",
    )

    if expected_mime_type and expected_mime_type.lower() != detected_mime.lower():
        raise AppError(
            message="Stored fundus image MIME type does not match verified image signature.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_IMAGE_TYPE",
        )

    if width < MIN_FUNDUS_IMAGE_DIMENSION or height < MIN_FUNDUS_IMAGE_DIMENSION:
        raise AppError(
            message=(
                f"Fundus image dimensions ({width}x{height}) are too small for AI analysis "
                f"(minimum {MIN_FUNDUS_IMAGE_DIMENSION}x{MIN_FUNDUS_IMAGE_DIMENSION})."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_IMAGE_DIMENSIONS",
        )

    prior_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with Image.open(BytesIO(content)) as img:
            original_mode = img.mode or "UNKNOWN"
            if original_mode not in _SUPPORTED_CHANNEL_MODES:
                raise AppError(
                    message=f"Unsupported fundus image color mode '{original_mode}'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    error_code="UNSUPPORTED_COLOR_CHANNELS",
                )
            img.load()
            rgb_image = img.convert("RGB")
            rgb_image.load()
    except AppError:
        raise
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        ValueError,
    ) as exc:
        raise AppError(
            message="Fundus image pixels could not be decoded safely.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_IMAGE_TYPE",
        ) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = prior_limit

    return ValidatedFundusImageData(
        ext=ext,
        mime_type=detected_mime,
        width=width,
        height=height,
        original_mode=original_mode,
        rgb_image=rgb_image,
    )
