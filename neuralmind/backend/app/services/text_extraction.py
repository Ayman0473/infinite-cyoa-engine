"""Document validation, text extraction, and content normalization."""

import io
import re
from pathlib import Path
from typing import Tuple

from docx import Document as DocxDocument
from pypdf import PdfReader

from app.core.config import get_settings
from app.core.exceptions import NeuralMindError


class UnsupportedFileError(NeuralMindError):
    """Raised when an uploaded file fails extension, size, or parsing checks."""


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from a filename."""
    base = Path(filename or "untitled.txt").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "document.txt"


def detect_file_type(filename: str) -> str:
    """Extract and validate normalized lowercase file extension."""
    ext = Path(filename).suffix.lstrip(".").lower()
    allowed = {item.lower() for item in get_settings().allowed_extensions}
    if ext not in allowed:
        supported = ", ".join(sorted(allowed))
        raise UnsupportedFileError(
            f"Unsupported file type '.{ext or 'none'}'. Allowed types: {supported}",
            status_code=400,
        )
    return ext


def validate_file_size(size_bytes: int) -> None:
    """Ensure uploaded file is non-empty and within configured size bounds."""
    settings = get_settings()
    if size_bytes <= 0:
        raise UnsupportedFileError("Uploaded file is empty.", status_code=400)
    if size_bytes > settings.max_upload_size_bytes:
        raise UnsupportedFileError(
            f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
            status_code=413,
        )


def clean_text(raw_text: str) -> str:
    """Normalize line endings, strip control characters, and collapse excess whitespace."""
    if not raw_text:
        return ""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Remove non-printable control chars except newline and tab
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Collapse spaces/tabs within lines
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    # Collapse 3+ consecutive blank lines into a single blank line
    normalized_lines: list[str] = []
    blank_run = 0
    for line in lines:
        if line == "":
            blank_run += 1
            if blank_run <= 1:
                normalized_lines.append("")
        else:
            blank_run = 0
            normalized_lines.append(line)
    return "\n".join(normalized_lines).strip()


def extract_text_from_bytes(data: bytes, file_type: str) -> str:
    """Extract and clean plain text from PDF, DOCX, Markdown, or TXT bytes."""
    normalized_type = file_type.lower().lstrip(".")
    if normalized_type in {"txt", "md"}:
        raw = _decode_text_bytes(data)
    elif normalized_type == "pdf":
        raw = _extract_pdf_text(data)
    elif normalized_type == "docx":
        raw = _extract_docx_text(data)
    else:
        raise UnsupportedFileError(
            f"No extractor available for file type '{normalized_type}'.",
            status_code=400,
        )

    cleaned = clean_text(raw)
    if not cleaned:
        raise UnsupportedFileError(
            "No extractable text content was found in the document.",
            status_code=422,
        )
    return cleaned


def derive_title(filename: str, explicit_title: str | None = None) -> str:
    """Derive a clean human-readable document title."""
    if explicit_title and explicit_title.strip():
        return explicit_title.strip()[:255]
    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    return (stem or "Untitled Document")[:255]


def prepare_upload(
    filename: str, data: bytes, explicit_title: str | None = None
) -> Tuple[str, str, str]:
    """Validate upload metadata and return (sanitized_filename, file_type, title)."""
    safe_name = sanitize_filename(filename)
    file_type = detect_file_type(safe_name)
    validate_file_size(len(data))
    title = derive_title(safe_name, explicit_title)
    return safe_name, file_type, title


def _decode_text_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(part for part in pages if part.strip())
    except Exception as exc:
        raise UnsupportedFileError(f"Failed to parse PDF document: {exc}", status_code=422) from exc


def _extract_docx_text(data: bytes) -> str:
    try:
        doc = DocxDocument(io.BytesIO(data))
        blocks: list[str] = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    blocks.append(row_text)
        return "\n\n".join(blocks)
    except Exception as exc:
        raise UnsupportedFileError(f"Failed to parse DOCX document: {exc}", status_code=422) from exc
