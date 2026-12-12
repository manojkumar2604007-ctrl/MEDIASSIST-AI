from dataclasses import dataclass
import hashlib
import re
from typing import Any, Optional


@dataclass(frozen=True)
class TextChunkCandidate:
    chunk_index: int
    chunk_text: str
    content_hash: str
    page_number: Optional[int]
    source_type: str
    source_record_id: str
    source_document_id: Optional[str]
    source_version: str
    source_title: str
    source_metadata: dict[str, Any]


def _normalize_text(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()


def split_text_into_chunks(
    text: str,
    *,
    chunk_size: int = 700,
    chunk_overlap: int = 100,
) -> list[str]:
    """Split clinical text into bounded overlapping chunks respecting sentence/word boundaries."""
    cleaned = _normalize_text(text)
    if not cleaned:
        return []
    if chunk_size <= 0:
        chunk_size = 700
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        chunk_overlap = min(100, max(0, chunk_size // 5))

    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    length = len(cleaned)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            # Prefer breaking at newline, period, or whitespace within the second half of the window
            window_floor = start + (chunk_size // 2)
            split_pos = -1
            for sep in ("\n", ". ", "; ", " "):
                candidate = cleaned.rfind(sep, window_floor, end)
                if candidate > split_pos:
                    split_pos = candidate + (1 if sep == "\n" else len(sep.rstrip()))
            if split_pos > window_floor:
                end = split_pos

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= length:
            break
        next_start = max(start + 1, end - chunk_overlap)
        start = next_start

    return chunks


def build_chunks_for_pages(
    pages: list[tuple[Optional[int], str, dict[str, Any]]],
    *,
    source_type: str,
    source_record_id: str,
    source_document_id: Optional[str],
    source_version: str,
    source_title: str,
    chunk_size: int,
    chunk_overlap: int,
) -> list[TextChunkCandidate]:
    """Build deduplicated chunk candidates across pages/sections while preserving metadata."""
    seen_hashes: set[str] = set()
    candidates: list[TextChunkCandidate] = []
    running_index = 0

    for page_number, raw_text, extra_meta in pages:
        for chunk_str in split_text_into_chunks(
            raw_text,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        ):
            digest = hashlib.sha256(
                f"{source_type}|{source_record_id}|{page_number}|{chunk_str}".encode(
                    "utf-8"
                )
            ).hexdigest()
            if digest in seen_hashes:
                continue
            seen_hashes.add(digest)
            candidates.append(
                TextChunkCandidate(
                    chunk_index=running_index,
                    chunk_text=chunk_str,
                    content_hash=digest,
                    page_number=page_number,
                    source_type=source_type,
                    source_record_id=source_record_id,
                    source_document_id=source_document_id,
                    source_version=source_version,
                    source_title=source_title[:255],
                    source_metadata={
                        "page_number": page_number,
                        **extra_meta,
                    },
                )
            )
            running_index += 1

    return candidates
