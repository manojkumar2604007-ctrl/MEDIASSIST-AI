from dataclasses import dataclass
from io import BytesIO
import os
import shutil
from typing import Optional

import fitz
from PIL import Image
import pytesseract

from app.core.config import Settings
from app.models.medical_document import ExtractionMethod

MAX_OCR_IMAGE_DIMENSION = 4500
MIN_DIGITAL_PDF_ALNUM_CHARS = 15


class OcrEngineError(Exception):
    """Controlled failure during PDF extraction or Tesseract OCR execution."""

    def __init__(self, error_code: str, message: str) -> None:
        self.error_code = error_code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class TesseractAvailability:
    available: bool
    executable_path: Optional[str]
    version: Optional[str]
    languages: list[str]
    error_message: Optional[str]


@dataclass(frozen=True)
class ExtractedPageContent:
    page_number: int
    extracted_text: str
    extraction_method: ExtractionMethod
    confidence_score: Optional[float]
    language: str


@dataclass(frozen=True)
class OcrExtractionResult:
    pages: list[ExtractedPageContent]
    overall_method: ExtractionMethod
    processing_engine: str


def resolve_tesseract_executable(settings: Optional[Settings] = None) -> Optional[str]:
    """Locate the system Tesseract OCR binary without guessing fake availability."""
    configured = settings.TESSERACT_CMD.strip() if settings and settings.TESSERACT_CMD else ""
    if configured and os.path.isfile(configured):
        return configured

    on_path = shutil.which("tesseract")
    if on_path:
        return on_path

    for win_path in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if os.path.isfile(win_path):
            return win_path
    return None


def check_tesseract_status(
    settings: Optional[Settings] = None,
    *,
    required_language: Optional[str] = None,
) -> TesseractAvailability:
    """Inspect whether the system Tesseract binary and requested language data exist."""
    lang = required_language or (
        settings.OCR_DEFAULT_LANGUAGE if settings else "eng"
    )
    exe_path = resolve_tesseract_executable(settings)
    if not exe_path:
        return TesseractAvailability(
            available=False,
            executable_path=None,
            version=None,
            languages=[],
            error_message=(
                "Tesseract OCR executable is not installed or not configured in TESSERACT_CMD/PATH. "
                "Digital PDF text extraction remains available, while scanned image/PDF OCR requires Tesseract."
            ),
        )

    pytesseract.pytesseract.tesseract_cmd = exe_path
    try:
        version_str = str(pytesseract.get_tesseract_version())
        languages = list(pytesseract.get_languages(config=""))
    except Exception as exc:
        return TesseractAvailability(
            available=False,
            executable_path=exe_path,
            version=None,
            languages=[],
            error_message=f"Unable to initialize Tesseract OCR ({type(exc).__name__}).",
        )

    if lang and languages and lang not in languages:
        return TesseractAvailability(
            available=False,
            executable_path=exe_path,
            version=version_str,
            languages=languages,
            error_message=f"Tesseract OCR language data '{lang}' is not installed.",
        )

    return TesseractAvailability(
        available=True,
        executable_path=exe_path,
        version=version_str,
        languages=languages,
        error_message=None,
    )


def _run_tesseract_on_pil_image(
    image: Image.Image,
    *,
    settings: Optional[Settings] = None,
    language: str = "eng",
) -> tuple[str, Optional[float]]:
    availability = check_tesseract_status(settings, required_language=language)
    if not availability.available:
        error_code = (
            "TESSERACT_LANGUAGE_MISSING"
            if availability.executable_path and "language data" in (availability.error_message or "").lower()
            else "TESSERACT_NOT_AVAILABLE"
        )
        raise OcrEngineError(
            error_code=error_code,
            message=availability.error_message
            or "Tesseract OCR is not available in this environment.",
        )

    # Bound oversized dimensions safely before passing to Tesseract
    working = image
    if max(working.size) > MAX_OCR_IMAGE_DIMENSION:
        working = working.copy()
        working.thumbnail((MAX_OCR_IMAGE_DIMENSION, MAX_OCR_IMAGE_DIMENSION))

    try:
        data = pytesseract.image_to_data(
            working,
            lang=language,
            output_type=pytesseract.Output.DICT,
        )
        text = pytesseract.image_to_string(working, lang=language).strip()
    except Exception as exc:
        raise OcrEngineError(
            error_code="TESSERACT_EXECUTION_FAILED",
            message=f"Tesseract OCR failed during page processing ({type(exc).__name__}).",
        ) from exc

    confidences: list[float] = []
    for raw_conf, raw_word in zip(
        data.get("conf", []),
        data.get("text", []),
    ):
        if not str(raw_word).strip():
            continue
        try:
            numeric = float(raw_conf)
            if numeric >= 0:
                confidences.append(numeric)
        except (TypeError, ValueError):
            continue

    mean_conf = (
        round(sum(confidences) / len(confidences), 2) if confidences else None
    )
    return text, mean_conf


def extract_document_pages(
    content: bytes,
    *,
    mime_type: str,
    settings: Optional[Settings] = None,
    language: str = "eng",
    max_pages: int = 20,
) -> OcrExtractionResult:
    """Extract text page-by-page using PyMuPDF digital extraction with Tesseract OCR fallback."""
    if mime_type == "application/pdf":
        pages_out: list[ExtractedPageContent] = []
        used_digital = False
        used_ocr = False

        try:
            with fitz.open(stream=content, filetype="pdf") as pdf_doc:
                if pdf_doc.is_encrypted or pdf_doc.needs_pass:
                    raise OcrEngineError(
                        error_code="ENCRYPTED_PDF_NOT_SUPPORTED",
                        message="Encrypted PDFs cannot be extracted.",
                    )
                if pdf_doc.page_count < 1:
                    raise OcrEngineError(
                        error_code="INVALID_PDF_STRUCTURE",
                        message="PDF contains no readable pages.",
                    )
                if pdf_doc.page_count > max_pages:
                    raise OcrEngineError(
                        error_code="PDF_PAGE_LIMIT_EXCEEDED",
                        message=f"PDF exceeds {max_pages}-page OCR limit.",
                    )

                for idx in range(pdf_doc.page_count):
                    page_num = idx + 1
                    page = pdf_doc.load_page(idx)
                    embedded_text = (page.get_text("text") or "").strip()
                    alnum_count = sum(1 for ch in embedded_text if ch.isalnum())

                    if alnum_count >= MIN_DIGITAL_PDF_ALNUM_CHARS:
                        used_digital = True
                        pages_out.append(
                            ExtractedPageContent(
                                page_number=page_num,
                                extracted_text=embedded_text,
                                extraction_method=ExtractionMethod.PDF_TEXT_EXTRACTION,
                                confidence_score=None,
                                language=language,
                            )
                        )
                    else:
                        has_raster = len(page.get_images(full=True)) > 0
                        if not has_raster and alnum_count == 0:
                            # Empty blank page with no embedded images: handle safely without forcing OCR failure
                            used_digital = True
                            pages_out.append(
                                ExtractedPageContent(
                                    page_number=page_num,
                                    extracted_text="",
                                    extraction_method=ExtractionMethod.PDF_TEXT_EXTRACTION,
                                    confidence_score=None,
                                    language=language,
                                )
                            )
                        else:
                            used_ocr = True
                            pix = page.get_pixmap(dpi=200)
                            with Image.open(BytesIO(pix.tobytes("png"))) as pil_img:
                                ocr_text, ocr_conf = _run_tesseract_on_pil_image(
                                    pil_img,
                                    settings=settings,
                                    language=language,
                                )
                            pages_out.append(
                                ExtractedPageContent(
                                    page_number=page_num,
                                    extracted_text=ocr_text,
                                    extraction_method=ExtractionMethod.TESSERACT_OCR,
                                    confidence_score=ocr_conf,
                                    language=language,
                                )
                            )
        except OcrEngineError:
            raise
        except Exception as exc:
            raise OcrEngineError(
                error_code="PDF_EXTRACTION_FAILED",
                message=f"PDF extraction failed safely ({type(exc).__name__}).",
            ) from exc

        if used_digital and used_ocr:
            overall = ExtractionMethod.MIXED
            engine_label = "PyMuPDF + Tesseract OCR"
        elif used_ocr:
            overall = ExtractionMethod.TESSERACT_OCR
            engine_label = "Tesseract OCR (PyMuPDF Raster)"
        else:
            overall = ExtractionMethod.PDF_TEXT_EXTRACTION
            engine_label = "PyMuPDF Digital PDF"

        return OcrExtractionResult(
            pages=pages_out,
            overall_method=overall,
            processing_engine=engine_label,
        )

    # Single-page image OCR
    try:
        with Image.open(BytesIO(content)) as pil_img:
            text, conf = _run_tesseract_on_pil_image(
                pil_img,
                settings=settings,
                language=language,
            )
    except OcrEngineError:
        raise
    except Exception as exc:
        raise OcrEngineError(
            error_code="IMAGE_OCR_FAILED",
            message=f"Image OCR failed safely ({type(exc).__name__}).",
        ) from exc

    return OcrExtractionResult(
        pages=[
            ExtractedPageContent(
                page_number=1,
                extracted_text=text,
                extraction_method=ExtractionMethod.TESSERACT_OCR,
                confidence_score=conf,
                language=language,
            )
        ],
        overall_method=ExtractionMethod.TESSERACT_OCR,
        processing_engine="Tesseract OCR",
    )
