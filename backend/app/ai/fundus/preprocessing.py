from dataclasses import dataclass

from fastapi import status
import numpy as np
from PIL import Image
import torch

from app.core.exceptions import AppError

DEFAULT_PREPROCESSING_VERSION = "swinv2-512-rgb-v1"
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


@dataclass(frozen=True)
class PreprocessedFundusTensor:
    pixel_values: torch.Tensor
    preprocessing_version: str
    input_size: int
    original_width: int
    original_height: int
    color_mode: str = "RGB"


def preprocess_fundus_image(
    image: Image.Image,
    *,
    input_size: int = 512,
    preprocessing_version: str = DEFAULT_PREPROCESSING_VERSION,
) -> PreprocessedFundusTensor:
    """Convert fundus RGB image to normalized (1, 3, input_size, input_size) float32 tensor.

    Matches `pamixsun/swinv2_tiny_for_glaucoma_classification` preprocessor_config.json:
    - RGB conversion
    - Bicubic resize to (input_size, input_size) without synthetic enhancement or cropping
    - Rescale pixel values by 1/255
    - Normalize with ImageNet mean/std
    """
    if input_size < 224 or input_size > 1024:
        raise AppError(
            message="Configured fundus model input size is outside safe bounds.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="PREPROCESSING_CONFIG_INVALID",
        )

    try:
        orig_w, orig_h = image.size
        rgb = image.convert("RGB") if image.mode != "RGB" else image
        resized = rgb.resize((input_size, input_size), Image.Resampling.BICUBIC)

        arr = np.asarray(resized, dtype=np.float32)
        if arr.ndim != 3 or arr.shape != (input_size, input_size, 3):
            raise ValueError(f"Unexpected preprocessed array shape: {arr.shape}")

        arr = arr * (1.0 / 255.0)
        mean = np.array(IMAGENET_MEAN, dtype=np.float32).reshape(1, 1, 3)
        std = np.array(IMAGENET_STD, dtype=np.float32).reshape(1, 1, 3)
        normalized = (arr - mean) / std

        # Convert HWC -> NCHW tensor
        chw = np.transpose(normalized, (2, 0, 1)).copy()
        tensor = torch.from_numpy(chw).unsqueeze(0).to(dtype=torch.float32)

        expected_shape = (1, 3, input_size, input_size)
        if tuple(tensor.shape) != expected_shape or not bool(torch.isfinite(tensor).all()):
            raise ValueError(f"Invalid preprocessed tensor shape/values: {tuple(tensor.shape)}")
    except AppError:
        raise
    except Exception as exc:
        raise AppError(
            message="Unable to preprocess fundus image into the expected model tensor shape.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="PREPROCESSING_FAILED",
        ) from exc

    return PreprocessedFundusTensor(
        pixel_values=tensor,
        preprocessing_version=preprocessing_version,
        input_size=input_size,
        original_width=int(orig_w),
        original_height=int(orig_h),
    )
