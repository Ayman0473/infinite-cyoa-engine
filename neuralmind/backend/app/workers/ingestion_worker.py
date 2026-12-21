"""Background document processing pipeline: extraction, cleaning, chunking, and embedding."""

from pathlib import Path
from typing import Callable, Optional

from sqlalchemy import delete
from sqlalchemy.orm import Session, sessionmaker

from app.ai.provider import get_llm_provider
from app.core.config import get_settings
from app.database.base import utc_now
from app.database.session import SessionLocal
from app.embeddings.provider import get_embedding_provider
from app.models.chat import ActivityLog
from app.models.document import Document, DocumentChunk, ProcessingStatus
from app.services.chunking import chunk_text
from app.services.graph_service import persist_extraction_for_document
from app.services.text_extraction import clean_text, extract_text_from_bytes


def get_stored_document_path(user_id: str, document_id: str, filename: str) -> Path:
    """Resolve safe per-user storage path for an uploaded document."""
    base_dir = get_settings().upload_path.resolve()
    user_dir = (base_dir / user_id).resolve()
    if base_dir not in user_dir.parents and user_dir != base_dir:
        raise ValueError("Invalid upload directory resolution")
    user_dir.mkdir(parents=True, exist_ok=True)
    target = (user_dir / f"{document_id}_{Path(filename).name}").resolve()
    if user_dir not in target.parents:
        raise ValueError("Invalid document storage path")
    return target


def process_document_pipeline(
    document_id: str,
    raw_bytes: Optional[bytes] = None,
    session_factory: Callable[[], Session] = SessionLocal,
) -> None:
    """Execute text extraction, normalization, chunking, and embedding generation."""
    db = session_factory()
    try:
        doc = db.get(Document, document_id)
        if doc is None:
            return

        doc.processing_status = ProcessingStatus.PROCESSING.value
        doc.error_message = None
        db.add(doc)
        db.commit()

        if doc.file_type == "paste":
            cleaned = clean_text(doc.content)
            if not cleaned:
                raise ValueError("Pasted text contains no processable content.")
        else:
            payload = raw_bytes
            if payload is None:
                file_path = get_stored_document_path(doc.user_id, doc.id, doc.filename)
                if not file_path.exists():
                    raise FileNotFoundError(
                        "Original uploaded file is no longer available for reprocessing."
                    )
                payload = file_path.read_bytes()
            cleaned = extract_text_from_bytes(payload, doc.file_type)

        chunks = chunk_text(cleaned)
        if not chunks:
            raise ValueError("Document produced zero text chunks after normalization.")

        embedder = get_embedding_provider()
        vectors = embedder.embed_texts([chunk.content for chunk in chunks])

        # Replace prior chunks on retry/reprocess for idempotency
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))

        for chunk, vector in zip(chunks, vectors):
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    user_id=doc.user_id,
                    chunk_index=chunk.index,
                    content=chunk.content,
                    token_count=chunk.token_count,
                    embedding=vector,
                )
            )

        doc.content = cleaned
        extraction = get_llm_provider().extract_knowledge(
            text=cleaned, document_title=doc.title
        )
        entity_count, rel_count = persist_extraction_for_document(
            db=db, document=doc, extraction=extraction
        )

        doc.processing_status = ProcessingStatus.COMPLETED.value
        doc.error_message = None
        doc.processed_at = utc_now()
        db.add(doc)

        db.add(
            ActivityLog(
                user_id=doc.user_id,
                action="document_processed",
                target_type="document",
                target_id=doc.id,
                summary=(
                    f"Processed '{doc.title}': {len(chunks)} chunks, "
                    f"{entity_count} entities, {rel_count} relationships."
                ),
            )
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        failed_doc = db.get(Document, document_id)
        if failed_doc is not None:
            failed_doc.processing_status = ProcessingStatus.FAILED.value
            failed_doc.error_message = str(exc)[:1000]
            db.add(failed_doc)
            db.add(
                ActivityLog(
                    user_id=failed_doc.user_id,
                    action="document_failed",
                    target_type="document",
                    target_id=failed_doc.id,
                    summary=f"Processing failed for '{failed_doc.title}'.",
                )
            )
            db.commit()
    finally:
        db.close()


def make_session_factory_from_session(db: Session) -> Callable[[], Session]:
    """Create a session factory bound to the same SQLAlchemy engine as `db`."""
    bind = db.get_bind()
    return sessionmaker(
        bind=bind,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )
