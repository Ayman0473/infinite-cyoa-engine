"""Paragraph- and sentence-aware text chunking with configurable overlap."""

import re
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class TextChunk:
    """Single document chunk ready for embedding and retrieval."""

    index: int
    content: str
    token_count: int


def estimate_token_count(text: str) -> int:
    """Estimate word/subword count for chunk sizing and telemetry."""
    return len(re.findall(r"\S+", text))


def chunk_text(
    text: str,
    max_chars: int = 800,
    overlap_chars: int = 120,
) -> List[TextChunk]:
    """Split normalized text into overlapping semantic chunks.

    Prefers paragraph boundaries (`\\n\\n`), falling back to sentence boundaries
    and word-boundary slicing for very long paragraphs.
    """
    cleaned = text.strip()
    if not cleaned:
        return []

    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("overlap_chars must be in [0, max_chars)")

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    units: List[str] = []
    for para in paragraphs:
        if len(para) <= max_chars:
            units.append(para)
        else:
            units.extend(_split_long_paragraph(para, max_chars))

    raw_chunks: List[str] = []
    current = ""
    for unit in units:
        separator = "\n\n" if current else ""
        candidate = f"{current}{separator}{unit}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                raw_chunks.append(current)
            tail = current[-overlap_chars:].strip() if (current and overlap_chars > 0) else ""
            if tail and len(tail) + len(unit) + 1 <= max_chars:
                current = f"{tail} {unit}"
            else:
                current = unit

    if current:
        raw_chunks.append(current)

    return [
        TextChunk(
            index=idx,
            content=chunk_content,
            token_count=estimate_token_count(chunk_content),
        )
        for idx, chunk_content in enumerate(raw_chunks)
    ]


def _split_long_paragraph(paragraph: str, max_chars: int) -> List[str]:
    sentences = re.split(r"(?<=[.!?])\s+", paragraph)
    pieces: List[str] = []
    buffer = ""
    for sentence in sentences:
        if len(sentence) > max_chars:
            if buffer:
                pieces.append(buffer)
                buffer = ""
            pieces.extend(_hard_word_split(sentence, max_chars))
            continue
        candidate = f"{buffer} {sentence}".strip() if buffer else sentence
        if len(candidate) <= max_chars:
            buffer = candidate
        else:
            if buffer:
                pieces.append(buffer)
            buffer = sentence
    if buffer:
        pieces.append(buffer)
    return pieces


def _hard_word_split(text: str, max_chars: int) -> List[str]:
    words = text.split()
    parts: List[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip() if current else word
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                parts.append(current)
            current = word[:max_chars] if len(word) > max_chars else word
    if current:
        parts.append(current)
    return parts
