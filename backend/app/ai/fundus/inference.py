from typing import Optional

from app.ai.fundus.model_adapter import FundusInferenceOutput, FundusModelAdapter
from app.ai.fundus.preprocessing import preprocess_fundus_image
from app.ai.fundus.validation import validate_fundus_bytes_for_inference
from app.services.storage_service import MAX_FUNDUS_IMAGE_BYTES


class FundusAiInferenceRunner:
    """End-to-end bounded local inference pipeline: validate -> preprocess -> predict."""

    def __init__(
        self,
        adapter: FundusModelAdapter,
        *,
        input_size: int = 512,
        preprocessing_version: str = "swinv2-512-rgb-v1",
        max_bytes: int = MAX_FUNDUS_IMAGE_BYTES,
        max_pixels: int = 40_000_000,
    ) -> None:
        self.adapter = adapter
        self.input_size = input_size
        self.preprocessing_version = preprocessing_version
        self.max_bytes = max_bytes
        self.max_pixels = max_pixels

    def run_from_bytes(
        self,
        content: bytes,
        *,
        expected_mime_type: Optional[str] = None,
    ) -> FundusInferenceOutput:
        validated = validate_fundus_bytes_for_inference(
            content,
            expected_mime_type=expected_mime_type,
            max_bytes=self.max_bytes,
            max_pixels=self.max_pixels,
        )
        preprocessed = preprocess_fundus_image(
            validated.rgb_image,
            input_size=self.input_size,
            preprocessing_version=self.preprocessing_version,
        )
        return self.adapter.predict(preprocessed)
