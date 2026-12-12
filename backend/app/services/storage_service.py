from io import BytesIO
import logging
import os
import posixpath
from typing import Optional
from uuid import UUID, uuid4

from fastapi import status
import httpx
import fitz
from PIL import Image, UnidentifiedImageError

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

MAX_PROFILE_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

MAX_VERIFICATION_DOC_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_VERIFICATION_DOC_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}

MAX_FUNDUS_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_FUNDUS_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "tif", "tiff"}

MAX_OCT_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_OCT_SCAN_EXTENSIONS = {"jpg", "jpeg", "png", "tif", "tiff"}
ALLOWED_OCT_REPORT_EXTENSIONS = {"pdf"}

MAX_MEDICAL_DOCUMENT_BYTES = 15 * 1024 * 1024  # 15 MB
MAX_MEDICAL_DOCUMENT_PDF_PAGES = 20
ALLOWED_MEDICAL_DOCUMENT_EXTENSIONS = {"pdf", "jpg", "jpeg", "png", "tif", "tiff"}

_SAFE_MAX_IMAGE_PIXELS = 40_000_000
_DANGEROUS_SIGNATURES = (
    b"<svg",
    b"<html",
    b"<!doctype",
    b"<script",
    b"mz",
    b"\x7felf",
    b"#!",
)


def detect_validated_image_format(content: bytes) -> tuple[str, str]:
    """Validate actual image file magic bytes (JPG, PNG, WebP) and return (ext, mime_type)."""
    if not content:
        raise AppError(
            message="Uploaded image file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_FILE",
        )
    if len(content) > MAX_PROFILE_IMAGE_BYTES:
        raise AppError(
            message="Profile image exceeds maximum allowed size of 2 MB.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE
            if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
            else 413,
            error_code="FILE_TOO_LARGE",
        )

    # JPEG magic bytes: FF D8 FF
    if len(content) >= 3 and content[:3] == b"\xff\xd8\xff":
        return "jpg", "image/jpeg"

    # PNG magic bytes: 89 50 4E 47 0D 0A 1A 0A
    if len(content) >= 8 and content[:8] == b"\x89PNG\r\n\x1a\n":
        return "png", "image/png"

    # WebP magic bytes: RIFF <4 bytes> WEBP
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp", "image/webp"

    raise AppError(
        message="Unsupported image file. Only valid JPG, JPEG, PNG, and WebP images are permitted.",
        status_code=status.HTTP_400_BAD_REQUEST,
        error_code="INVALID_IMAGE_TYPE",
    )


def validate_filename_extension(
    filename: Optional[str],
    *,
    allowed_extensions: set[str] = ALLOWED_IMAGE_EXTENSIONS,
    error_message: str = "Only JPG, JPEG, PNG, and WebP file extensions are allowed.",
    error_code: str = "INVALID_IMAGE_TYPE",
) -> None:
    """Reject obvious disallowed/executable filenames before reading full payload when provided."""
    if not filename:
        return
    clean_name = filename.strip()
    if "/" in clean_name or "\\" in clean_name or ".." in clean_name:
        raise AppError(
            message="Invalid filename.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_FILENAME",
        )
    if "." in clean_name:
        ext = clean_name.rsplit(".", 1)[-1].lower()
        if ext not in allowed_extensions:
            raise AppError(
                message=error_message,
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code=error_code,
            )


def sanitize_original_filename(filename: Optional[str], fallback_ext: str) -> str:
    """Return a safe display basename with path components stripped."""
    if not filename:
        return f"document.{fallback_ext}"
    basename = os.path.basename(filename.strip())
    safe_chars = [ch for ch in basename if ch.isalnum() or ch in {".", "-", "_", " "}]
    cleaned = "".join(safe_chars).strip()
    if not cleaned:
        return f"document.{fallback_ext}"
    return cleaned[:255]


def detect_validated_verification_document_format(content: bytes) -> tuple[str, str]:
    """Validate actual verification document magic bytes (PDF, JPG, PNG) up to 5 MB."""
    if not content:
        raise AppError(
            message="Uploaded verification document is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_FILE",
        )
    if len(content) > MAX_VERIFICATION_DOC_BYTES:
        raise AppError(
            message="Verification document exceeds maximum allowed size of 5 MB.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE
            if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
            else 413,
            error_code="FILE_TOO_LARGE",
        )

    if len(content) >= 5 and content[:5] == b"%PDF-":
        return "pdf", "application/pdf"

    if len(content) >= 3 and content[:3] == b"\xff\xd8\xff":
        return "jpg", "image/jpeg"

    if len(content) >= 8 and content[:8] == b"\x89PNG\r\n\x1a\n":
        return "png", "image/png"

    raise AppError(
        message="Unsupported document format. Only valid PDF, JPG, JPEG, and PNG files are accepted.",
        status_code=status.HTTP_400_BAD_REQUEST,
        error_code="INVALID_DOCUMENT_TYPE",
    )


def _reject_dangerous_payload(content: bytes) -> None:
    prefix = content[:512].lstrip().lower()
    for sig in _DANGEROUS_SIGNATURES:
        if prefix.startswith(sig):
            raise AppError(
                message="Disallowed or potentially unsafe file content rejected.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="UNSAFE_FILE_TYPE",
            )


def validate_and_inspect_clinical_image(
    content: bytes,
    *,
    max_bytes: int = MAX_FUNDUS_IMAGE_BYTES,
    context_label: str = "Clinical image",
) -> tuple[str, str, int, int]:
    """Validate JPG/PNG/TIFF magic bytes, safe limits, and parse width/height via Pillow."""
    if not content:
        raise AppError(
            message=f"{context_label} file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_FILE",
        )
    if len(content) > max_bytes:
        raise AppError(
            message=f"{context_label} exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE
            if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
            else 413,
            error_code="FILE_TOO_LARGE",
        )

    _reject_dangerous_payload(content)

    # Check explicit magic bytes for JPEG, PNG, and TIFF
    detected_mime: Optional[str] = None
    detected_ext: Optional[str] = None
    if len(content) >= 3 and content[:3] == b"\xff\xd8\xff":
        detected_ext, detected_mime = "jpg", "image/jpeg"
    elif len(content) >= 8 and content[:8] == b"\x89PNG\r\n\x1a\n":
        detected_ext, detected_mime = "png", "image/png"
    elif len(content) >= 4 and content[:4] in (b"II*\x00", b"MM\x00*"):
        detected_ext, detected_mime = "tiff", "image/tiff"

    if not detected_ext or not detected_mime:
        raise AppError(
            message=f"Unsupported {context_label.lower()} format. Only valid JPG, JPEG, PNG, and TIFF images are allowed.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_IMAGE_TYPE",
        )

    prior_limit = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = _SAFE_MAX_IMAGE_PIXELS
    try:
        with Image.open(BytesIO(content)) as img:
            img_format = (img.format or "").upper()
            if img_format not in {"JPEG", "PNG", "TIFF"}:
                raise AppError(
                    message=f"Unsupported {context_label.lower()} container format.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    error_code="INVALID_IMAGE_TYPE",
                )
            width, height = img.size
            img.verify()
    except AppError:
        raise
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        ValueError,
    ) as exc:
        raise AppError(
            message=f"{context_label} could not be parsed as a valid image.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_IMAGE_TYPE",
        ) from exc
    finally:
        Image.MAX_IMAGE_PIXELS = prior_limit

    if width < 1 or height < 1 or width > 25000 or height > 25000:
        raise AppError(
            message=f"{context_label} dimensions ({width}x{height}) are out of valid clinical bounds.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_IMAGE_DIMENSIONS",
        )

    return detected_ext, detected_mime, int(width), int(height)


def detect_validated_oct_report_pdf(
    content: bytes,
    *,
    max_bytes: int = MAX_OCT_FILE_BYTES,
) -> tuple[str, str]:
    """Validate OCT PDF report magic bytes and size limit."""
    if not content:
        raise AppError(
            message="Uploaded OCT report file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_FILE",
        )
    if len(content) > max_bytes:
        raise AppError(
            message=f"OCT report exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE
            if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
            else 413,
            error_code="FILE_TOO_LARGE",
        )
    _reject_dangerous_payload(content)
    if len(content) < 5 or content[:5] != b"%PDF-":
        raise AppError(
            message="Unsupported OCT report format. Only valid PDF files are accepted.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_REPORT_TYPE",
        )
    return "pdf", "application/pdf"


def build_fundus_image_key(*, patient_user_id: UUID, ext: str) -> str:
    """Generate a UUID-based object key for private fundus images."""
    return f"fundus/{patient_user_id}/{uuid4().hex}.{ext}"


def build_oct_scan_key(*, patient_user_id: UUID, ext: str) -> str:
    """Generate a UUID-based object key for private OCT scan images."""
    return f"oct-scans/{patient_user_id}/{uuid4().hex}.{ext}"


def build_oct_report_key(*, patient_user_id: UUID, ext: str = "pdf") -> str:
    """Generate a UUID-based object key for private OCT PDF reports."""
    return f"oct-reports/{patient_user_id}/{uuid4().hex}.{ext}"


def build_medical_document_key(*, patient_user_id: UUID, ext: str) -> str:
    """Generate a UUID-based object key for private medical documents."""
    return f"medical-documents/{patient_user_id}/{uuid4().hex}.{ext}"


def validate_medical_document_payload(
    content: bytes,
) -> tuple[str, str, Optional[int]]:
    """Validate PDF (<=20 pages, unencrypted) or JPG/PNG/TIFF document up to 15 MB."""
    if not content:
        raise AppError(
            message="Uploaded medical document is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_FILE",
        )
    if len(content) > MAX_MEDICAL_DOCUMENT_BYTES:
        raise AppError(
            message="Medical document exceeds maximum allowed size of 15 MB.",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE
            if hasattr(status, "HTTP_413_CONTENT_TOO_LARGE")
            else 413,
            error_code="FILE_TOO_LARGE",
        )

    _reject_dangerous_payload(content)

    if len(content) >= 5 and content[:5] == b"%PDF-":
        try:
            with fitz.open(stream=content, filetype="pdf") as pdf_doc:
                if pdf_doc.is_encrypted or pdf_doc.needs_pass:
                    raise AppError(
                        message="Encrypted or password-protected PDF documents are not supported.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        error_code="ENCRYPTED_PDF_NOT_SUPPORTED",
                    )
                page_count = int(pdf_doc.page_count)
        except AppError:
            raise
        except Exception as exc:
            raise AppError(
                message="Uploaded PDF document appears malformed or unreadable.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="INVALID_PDF_STRUCTURE",
            ) from exc

        if page_count < 1:
            raise AppError(
                message="PDF document contains no readable pages.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="INVALID_PDF_STRUCTURE",
            )
        if page_count > MAX_MEDICAL_DOCUMENT_PDF_PAGES:
            raise AppError(
                message=f"PDF document exceeds maximum OCR processing limit of {MAX_MEDICAL_DOCUMENT_PDF_PAGES} pages.",
                status_code=status.HTTP_400_BAD_REQUEST,
                error_code="PDF_PAGE_LIMIT_EXCEEDED",
            )
        return "pdf", "application/pdf", page_count

    ext, mime_type, _width, _height = validate_and_inspect_clinical_image(
        content,
        max_bytes=MAX_MEDICAL_DOCUMENT_BYTES,
        context_label="Medical document image",
    )
    return ext, mime_type, 1


def assert_owned_clinical_key(
    key: str,
    *,
    patient_user_id: UUID,
    prefix_root: str,
) -> str:
    """Prevent path traversal and verify clinical object key belongs to expected patient prefix."""
    normalized = posixpath.normpath(key)
    expected_prefix = f"{prefix_root}/{patient_user_id}/"
    if (
        not key
        or ".." in key
        or key.startswith("/")
        or normalized != key
        or not key.startswith(expected_prefix)
    ):
        raise AppError(
            message="Access to clinical storage object is forbidden.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN_STORAGE_KEY",
        )
    return key


def build_profile_image_key(*, role: str, user_id: UUID, ext: str) -> str:
    """Generate a non-predictable, path-safe Supabase Storage object key."""
    return f"{role}/{user_id}/{uuid4().hex}.{ext}"


def build_verification_document_key(
    *,
    doctor_user_id: UUID,
    application_id: UUID,
    ext: str,
) -> str:
    """Generate a UUID-based object key for private verification documents."""
    return f"doctor-verification/{doctor_user_id}/{application_id}/{uuid4().hex}.{ext}"


def assert_owned_storage_key(key: str, *, user_id: UUID, role: str) -> str:
    """Prevent path traversal and verify storage key belongs to the authenticated user."""
    normalized = posixpath.normpath(key)
    expected_prefix = f"{role}/{user_id}/"
    if (
        not key
        or ".." in key
        or key.startswith("/")
        or normalized != key
        or not key.startswith(expected_prefix)
    ):
        raise AppError(
            message="Access to storage object is forbidden.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN_STORAGE_KEY",
        )
    return key


def assert_owned_verification_key(key: str, *, doctor_user_id: UUID) -> str:
    """Prevent path traversal and verify verification document storage key belongs to doctor."""
    normalized = posixpath.normpath(key)
    expected_prefix = f"doctor-verification/{doctor_user_id}/"
    if (
        not key
        or ".." in key
        or key.startswith("/")
        or normalized != key
        or not key.startswith(expected_prefix)
    ):
        raise AppError(
            message="Access to verification document is forbidden.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN_STORAGE_KEY",
        )
    return key


class SupabaseStorageService:
    """Backend-controlled private Supabase Storage client for profile images and verification documents."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        *,
        default_bucket: Optional[str] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._default_bucket = default_bucket

    @property
    def is_configured(self) -> bool:
        return bool(
            self.settings.SUPABASE_URL.strip()
            and self.settings.SUPABASE_SERVICE_ROLE_KEY.strip()
        )

    @property
    def bucket(self) -> str:
        return self._default_bucket or self.settings.SUPABASE_PROFILE_IMAGES_BUCKET

    def _resolve_bucket(self, bucket: Optional[str] = None) -> str:
        return bucket or self.bucket

    def _base_storage_url(self) -> str:
        return self.settings.SUPABASE_URL.strip().rstrip("/") + "/storage/v1"

    def _auth_headers(self) -> dict[str, str]:
        service_key = self.settings.SUPABASE_SERVICE_ROLE_KEY.strip()
        return {
            "Authorization": f"Bearer {service_key}",
            "apikey": service_key,
        }

    def _require_configured(self) -> None:
        if not self.is_configured:
            raise AppError(
                message=(
                    "Supabase Storage is not configured. Set SUPABASE_URL and "
                    "SUPABASE_SERVICE_ROLE_KEY in backend/.env to manage private files."
                ),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                error_code="STORAGE_NOT_CONFIGURED",
            )

    def upload_object(
        self,
        *,
        object_key: str,
        content: bytes,
        mime_type: str,
        bucket: Optional[str] = None,
    ) -> str:
        self._require_configured()
        target_bucket = self._resolve_bucket(bucket)
        url = f"{self._base_storage_url()}/object/{target_bucket}/{object_key}"
        headers = {
            **self._auth_headers(),
            "Content-Type": mime_type,
            "x-upsert": "true",
        }
        try:
            response = httpx.post(url, content=content, headers=headers, timeout=10.0)
        except httpx.HTTPError as exc:
            logger.warning("Supabase Storage upload network error: %s", type(exc).__name__)
            raise AppError(
                message="Unable to upload file to storage service.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="STORAGE_UPLOAD_FAILED",
            ) from exc

        if response.status_code >= 400:
            logger.warning("Supabase Storage upload failed with HTTP %s", response.status_code)
            raise AppError(
                message="File upload rejected by storage provider.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="STORAGE_UPLOAD_FAILED",
            )
        return object_key

    def upload_profile_image(
        self,
        *,
        object_key: str,
        content: bytes,
        mime_type: str,
    ) -> str:
        return self.upload_object(
            object_key=object_key,
            content=content,
            mime_type=mime_type,
            bucket=self.settings.SUPABASE_PROFILE_IMAGES_BUCKET,
        )

    def create_signed_url(
        self,
        object_key: str,
        *,
        bucket: Optional[str] = None,
    ) -> tuple[str, int]:
        self._require_configured()
        target_bucket = self._resolve_bucket(bucket)
        expires_in = self.settings.SUPABASE_SIGNED_URL_EXPIRE_SECONDS
        url = f"{self._base_storage_url()}/object/sign/{target_bucket}/{object_key}"
        try:
            response = httpx.post(
                url,
                json={"expiresIn": expires_in},
                headers=self._auth_headers(),
                timeout=8.0,
            )
        except httpx.HTTPError as exc:
            logger.warning("Supabase Storage sign network error: %s", type(exc).__name__)
            raise AppError(
                message="Unable to generate signed file URL.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="STORAGE_SIGN_FAILED",
            ) from exc

        if response.status_code >= 400:
            logger.warning("Supabase Storage sign failed with HTTP %s", response.status_code)
            raise AppError(
                message="Storage provider could not sign file URL.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="STORAGE_SIGN_FAILED",
            )

        payload = response.json()
        signed_path = payload.get("signedURL") or payload.get("signedUrl") or ""
        if not signed_path:
            raise AppError(
                message="Storage provider returned an invalid signed URL payload.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="STORAGE_SIGN_FAILED",
            )

        if signed_path.startswith("http://") or signed_path.startswith("https://"):
            return signed_path, expires_in
        if not signed_path.startswith("/"):
            signed_path = "/" + signed_path
        return f"{self._base_storage_url()}{signed_path}", expires_in

    def download_object(
        self,
        object_key: str,
        *,
        bucket: Optional[str] = None,
    ) -> bytes:
        """Download raw bytes from private Supabase Storage using backend service-role credentials."""
        self._require_configured()
        target_bucket = self._resolve_bucket(bucket)
        url = f"{self._base_storage_url()}/object/{target_bucket}/{object_key}"
        try:
            response = httpx.get(url, headers=self._auth_headers(), timeout=15.0)
        except httpx.HTTPError as exc:
            logger.warning("Supabase Storage download network error: %s", type(exc).__name__)
            raise AppError(
                message="Unable to retrieve file from private storage.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="STORAGE_DOWNLOAD_FAILED",
            ) from exc

        if response.status_code >= 400:
            logger.warning("Supabase Storage download failed with HTTP %s", response.status_code)
            raise AppError(
                message="Private file could not be downloaded from storage provider.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                error_code="STORAGE_DOWNLOAD_FAILED",
            )
        return response.content

    def delete_object(
        self,
        object_key: str,
        *,
        bucket: Optional[str] = None,
    ) -> None:
        if not self.is_configured or not object_key:
            return
        target_bucket = self._resolve_bucket(bucket)
        url = f"{self._base_storage_url()}/object/{target_bucket}"
        try:
            response = httpx.request(
                "DELETE",
                url,
                json={"prefixes": [object_key]},
                headers=self._auth_headers(),
                timeout=8.0,
            )
            if response.status_code >= 400:
                logger.warning("Supabase Storage delete returned HTTP %s", response.status_code)
        except httpx.HTTPError as exc:
            logger.warning("Supabase Storage delete error: %s", type(exc).__name__)
