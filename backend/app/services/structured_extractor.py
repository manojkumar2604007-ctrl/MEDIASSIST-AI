from dataclasses import dataclass
import re
from typing import Optional

from app.models.medical_document import ExtractionMethod


@dataclass(frozen=True)
class ExtractedCandidateField:
    field_name: str
    extracted_value: str
    source_page: int
    extraction_method: ExtractionMethod
    confidence_score: Optional[float]


_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "patient_name",
        re.compile(
            r"(?im)^(?:Patient(?:\s+Name)?|Name)\s*:\s*([A-Za-z][A-Za-z\s.'-]{1,100})$"
        ),
    ),
    (
        "document_date",
        re.compile(
            r"(?im)(?:Document\s*Date|Report\s*Date|Date\s*of\s*Visit|Visit\s*Date|Date)\s*:\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|[A-Z][a-z]{2,8}\s+\d{1,2},\s+\d{4})"
        ),
    ),
    (
        "examination_date",
        re.compile(
            r"(?im)Exam(?:ination)?\s*Date\s*:\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|[A-Z][a-z]{2,8}\s+\d{1,2},\s+\d{4})"
        ),
    ),
    (
        "hospital_or_clinic_name",
        re.compile(
            r"(?im)^(?:Hospital|Clinic|Center|Medical\s+Center)\s*:\s*([^\n]{3,140})$|^([A-Z][A-Za-z0-9\s&.,'-]{2,90}(?:Eye\s+(?:Hospital|Clinic|Institute|Center)|Ophthalmology\s+(?:Clinic|Center)|Medical\s+Center))$"
        ),
    ),
    (
        "doctor_name",
        re.compile(
            r"(?m)(?:Examining\s+(?:Doctor|Clinician)\s*:\s*|Physician\s*:\s*)?(Dr\.?\s+[A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){0,2})"
        ),
    ),
    (
        "registration_number",
        re.compile(
            r"(?im)(?:Reg(?:istration)?\s*(?:No|Number|#)|License\s*(?:No|#)|MRN)\s*[:#]?\s*([A-Za-z0-9\-/]{3,40})"
        ),
    ),
    (
        "right_eye_reference",
        re.compile(r"(?im)\b(?:OD|Right\s+Eye)\b\s*[:\-]\s*([^\n;]{2,140})"),
    ),
    (
        "left_eye_reference",
        re.compile(r"(?im)\b(?:OS|Left\s+Eye)\b\s*[:\-]\s*([^\n;]{2,140})"),
    ),
    (
        "visual_acuity_value",
        re.compile(
            r"(?im)(?:Visual\s*Acuity|VA|BCVA|UCVA)\s*(?:\((?:OD|OS|OU|Right|Left)\))?\s*[:\-]?\s*([^\n;]{0,25}?\b(?:(?:20|6)/\d{1,3}(?:[+-]\d)?|[+-]?\d\.\d|CF\s*@\s*\d+\s*m|HM|LP|NLP)\b)"
        ),
    ),
    (
        "intraocular_pressure_value",
        re.compile(
            r"(?im)(?:IOP|Intraocular\s+Pressure)\s*(?:\((?:OD|OS|OU|Right|Left)\))?\s*[:\-]?\s*([^\n;]{0,25}?\b\d{1,2}(?:\.\d)?\s*mmHg\b)"
        ),
    ),
    (
        "oct_reference",
        re.compile(
            r"(?im)\b(?:OCT\s+(?:RNFL|Macula|Optic\s+Disc|Angiography)|RNFL\s+Thickness|Central\s+Macular\s+Thickness)\b[^\n;]{0,120}"
        ),
    ),
    (
        "fundus_reference",
        re.compile(
            r"(?im)\b(?:Fundus|Optic\s+Disc|Cup[\s-]+to[\s-]+Disc|Macula|Retina)\b\s*[:\-]\s*([^\n;]{2,140})"
        ),
    ),
    (
        "diagnosis_text",
        re.compile(r"(?im)^(?:Diagnosis|Impression|Assessment)\s*:\s*([^\n]{2,200})$"),
    ),
    (
        "medication_name",
        re.compile(
            r"(?im)^(?:Medication|Medications|Rx|Eye\s*Drops?)\s*:\s*([^\n]{2,160})$"
        ),
    ),
    (
        "follow_up_date",
        re.compile(
            r"(?im)(?:Follow[\s-]*up(?:\s+Date)?|Next\s+Visit)\s*:\s*([^\n]{3,100})"
        ),
    ),
]


def extract_structured_fields_from_text(
    text: str,
    *,
    source_page: int,
    extraction_method: ExtractionMethod,
    confidence_score: Optional[float],
) -> list[ExtractedCandidateField]:
    """Deterministically parse candidate ophthalmology fields from extracted page text.

    Extracted values are strictly unverified candidates and must never auto-populate
    Phase 5 clinical encounters or diagnoses without clinician review.
    """
    if not text or not text.strip():
        return []

    seen: set[tuple[str, str, int]] = set()
    candidates: list[ExtractedCandidateField] = []

    for field_name, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            raw_val: Optional[str] = None
            if match.lastindex:
                for g_idx in range(1, match.lastindex + 1):
                    group_text = match.group(g_idx)
                    if group_text and group_text.strip():
                        raw_val = group_text.strip()
                        break
            else:
                raw_val = match.group(0).strip()

            if not raw_val:
                continue
            normalized = re.sub(r"\s+", " ", raw_val).strip(" .;,")
            if len(normalized) < 2:
                continue

            dedup_key = (field_name, normalized.lower(), source_page)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)

            candidates.append(
                ExtractedCandidateField(
                    field_name=field_name,
                    extracted_value=normalized[:500],
                    source_page=source_page,
                    extraction_method=extraction_method,
                    confidence_score=confidence_score,
                )
            )

    return candidates
