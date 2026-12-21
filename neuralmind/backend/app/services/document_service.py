"""Document management and ingestion orchestration service."""

from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import NeuralMindError, NotFoundError
from app.models.chat import ActivityLog
from app.models.document import Document, DocumentChunk, ProcessingStatus
from app.models.user import User
from app.schemas.document import (
    DocumentChunkRead,
    DocumentDetail,
    DocumentSummary,
    DocumentTextCreate,
)
from app.services.graph_service import clear_document_graph_contributions
from app.services.text_extraction import clean_text, prepare_upload
from app.workers.ingestion_worker import get_stored_document_path


def create_uploaded_document(
    db: Session,
    user: User,
    filename: str,
    raw_bytes: bytes,
    title: Optional[str] = None,
    source_url: Optional[str] = None,
) -> Tuple[Document, bytes]:
    """Validate upload, persist source file + pending Document row."""
    safe_name, file_type, resolved_title = prepare_upload(filename, raw_bytes, title)

    doc = Document(
        user_id=user.id,
        title=resolved_title,
        filename=safe_name,
        file_type=file_type,
        file_size_bytes=len(raw_bytes),
        content="",
        source_url=source_url.strip() if source_url else None,
        processing_status=ProcessingStatus.PENDING.value,
    )
    db.add(doc)
    db.flush()

    storage_path = get_stored_document_path(user.id, doc.id, safe_name)
    storage_path.write_bytes(raw_bytes)

    db.add(
        ActivityLog(
            user_id=user.id,
            action="document_uploaded",
            target_type="document",
            target_id=doc.id,
            summary=f"Uploaded '{doc.title}' ({doc.file_type.upper()}).",
        )
    )
    db.commit()
    db.refresh(doc)
    return doc, raw_bytes


def create_text_document(
    db: Session,
    user: User,
    payload: DocumentTextCreate,
) -> Document:
    """Create a pending Document from user-pasted plain or markdown text."""
    cleaned = clean_text(payload.content)
    if not cleaned:
        raise NeuralMindError("Document content cannot be empty.", status_code=400)

    title = payload.title.strip()
    doc = Document(
        user_id=user.id,
        title=title,
        filename=f"{title[:40].lower().replace(' ', '_') or 'pasted_note'}.txt",
        file_type="paste",
        file_size_bytes=len(cleaned.encode("utf-8")),
        content=cleaned,
        source_url=payload.source_url.strip() if payload.source_url else None,
        processing_status=ProcessingStatus.PENDING.value,
    )
    db.add(doc)
    db.flush()
    db.add(
        ActivityLog(
            user_id=user.id,
            action="document_created",
            target_type="document",
            target_id=doc.id,
            summary=f"Added text source '{doc.title}'.",
        )
    )
    db.commit()
    db.refresh(doc)
    return doc


def list_user_documents(db: Session, user: User) -> List[DocumentSummary]:
    """List all documents owned by `user` with chunk counts."""
    chunk_counts_subq = (
        select(
            DocumentChunk.document_id,
            func.count(DocumentChunk.id).label("chunk_count"),
        )
        .where(DocumentChunk.user_id == user.id)
        .group_by(DocumentChunk.document_id)
        .subquery()
    )

    stmt = (
        select(Document, func.coalesce(chunk_counts_subq.c.chunk_count, 0))
        .outerjoin(chunk_counts_subq, Document.id == chunk_counts_subq.c.document_id)
        .where(Document.user_id == user.id)
        .order_by(Document.created_at.desc())
    )

    rows = db.execute(stmt).all()
    return [_to_summary(doc, int(count)) for doc, count in rows]


def get_user_document_or_404(db: Session, user: User, document_id: str) -> Document:
    """Fetch a document owned by `user` or raise 404."""
    doc = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    if doc is None:
        raise NotFoundError("Document not found")
    return doc


def get_document_detail(db: Session, user: User, document_id: str) -> DocumentDetail:
    """Return full document metadata, normalized text, and ordered chunks."""
    doc = get_user_document_or_404(db, user, document_id)
    chunks = db.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == doc.id, DocumentChunk.user_id == user.id)
        .order_by(DocumentChunk.chunk_index.asc())
    ).all()

    chunk_reads = [
        DocumentChunkRead(
            id=chunk.id,
            document_id=chunk.document_id,
            chunk_index=chunk.chunk_index,
            content=chunk.content,
            token_count=chunk.token_count,
            has_embedding=bool(chunk.embedding),
            created_at=chunk.created_at,
        )
        for chunk in chunks
    ]

    summary = _to_summary(doc, len(chunk_reads))
    return DocumentDetail(
        **summary.model_dump(),
        content=doc.content,
        chunks=chunk_reads,
    )


def prepare_document_retry(db: Session, user: User, document_id: str) -> Document:
    """Reset a document to pending status so it can be reprocessed."""
    doc = get_user_document_or_404(db, user, document_id)
    doc.processing_status = ProcessingStatus.PENDING.value
    doc.error_message = None
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def delete_user_document(db: Session, user: User, document_id: str) -> None:
    """Delete a user's document, its chunks, graph contributions, and stored file."""
    doc = get_user_document_or_404(db, user, document_id)
    clear_document_graph_contributions(db, doc)
    if doc.file_type != "paste":
        try:
            path = get_stored_document_path(user.id, doc.id, doc.filename)
            if path.exists():
                path.unlink()
        except OSError:
            pass

    db.delete(doc)
    db.commit()


def _to_summary(doc: Document, chunk_count: int) -> DocumentSummary:
    return DocumentSummary(
        id=doc.id,
        title=doc.title,
        filename=doc.filename,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        processing_status=doc.processing_status,
        error_message=doc.error_message,
        chunk_count=chunk_count,
        entity_count=doc.entity_count,
        relationship_count=doc.relationship_count,
        source_url=doc.source_url,
        processed_at=doc.processed_at,
        created_at=doc.created_at,
    )
