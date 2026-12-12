import logging
import time
from typing import Optional

from fastapi import status
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from app.ai.prompts import OPHTHALMOLOGY_SYSTEM_INSTRUCTIONS
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


class GeminiClientService:
    """Google Gen AI SDK wrapper reading model/key/timeouts solely from backend settings."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    def _require_configured(self) -> tuple[str, str]:
        api_key = self.settings.GEMINI_API_KEY.strip()
        model_name = self.settings.GEMINI_MODEL.strip()
        if not api_key:
            raise AppError(
                message="Gemini AI service is not configured. Set GEMINI_API_KEY in backend/.env.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                error_code="AI_NOT_CONFIGURED",
            )
        if not model_name:
            raise AppError(
                message="Gemini model identifier is not configured. Set GEMINI_MODEL in backend/.env.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                error_code="GEMINI_MODEL_NOT_CONFIGURED",
            )
        return api_key, model_name

    def generate_grounded_response(self, *, user_prompt: str) -> str:
        api_key, model_name = self._require_configured()
        timeout_ms = int(self.settings.GEMINI_TIMEOUT_SECONDS * 1000)
        max_attempts = 1 + max(0, self.settings.GEMINI_MAX_RETRIES)

        client = genai.Client(
            api_key=api_key,
            http_options=genai_types.HttpOptions(timeout=timeout_ms),
        )
        config = genai_types.GenerateContentConfig(
            system_instruction=OPHTHALMOLOGY_SYSTEM_INSTRUCTIONS,
            temperature=0.2,
            max_output_tokens=1024,
        )

        last_error: Optional[AppError] = None
        for attempt in range(max_attempts):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=user_prompt,
                    config=config,
                )
                text = getattr(response, "text", None)
                if not isinstance(text, str) or not text.strip():
                    raise AppError(
                        message="Gemini AI returned an empty or invalid response.",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        error_code="GEMINI_INVALID_RESPONSE",
                    )
                return text.strip()
            except AppError as exc:
                last_error = exc
                break
            except TimeoutError as exc:
                last_error = AppError(
                    message="Gemini AI request timed out.",
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    error_code="GEMINI_TIMEOUT",
                )
                logger.warning("Gemini timeout on attempt %d", attempt + 1)
            except genai_errors.APIError as exc:
                code_num = getattr(exc, "code", None)
                msg_lower = str(exc).lower()
                if code_num in (401, 403) or "api key" in msg_lower or "unauthorized" in msg_lower:
                    raise AppError(
                        message="Gemini API authentication failed. Verify GEMINI_API_KEY configuration.",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        error_code="GEMINI_INVALID_KEY",
                    ) from exc
                if code_num == 429 or "quota" in msg_lower or "rate limit" in msg_lower:
                    last_error = AppError(
                        message="Gemini API quota or rate limit exceeded. Please try again later.",
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        error_code="GEMINI_QUOTA_EXCEEDED",
                    )
                elif code_num in (500, 502, 503, 504) or "unavailable" in msg_lower:
                    last_error = AppError(
                        message="Gemini AI service is temporarily unavailable.",
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        error_code="GEMINI_UNAVAILABLE",
                    )
                else:
                    last_error = AppError(
                        message="Gemini AI service returned an error response.",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        error_code="GEMINI_API_ERROR",
                    )
            except Exception as exc:
                msg_lower = str(exc).lower()
                if "timeout" in msg_lower or "timed out" in msg_lower:
                    last_error = AppError(
                        message="Gemini AI request timed out.",
                        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                        error_code="GEMINI_TIMEOUT",
                    )
                else:
                    logger.warning("Gemini request failed: %s", type(exc).__name__)
                    last_error = AppError(
                        message="Gemini AI service is temporarily unavailable.",
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        error_code="GEMINI_UNAVAILABLE",
                    )

            if attempt < max_attempts - 1:
                time.sleep(min(0.25 * (attempt + 1), 1.0))

        assert last_error is not None
        raise last_error
