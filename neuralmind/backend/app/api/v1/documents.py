"""Document upload, ingestion status, retry, and management endpoints."""

from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.document import DocumentDetail, DocumentSummary, DocumentTextCreate
from app.services import document_service
from app.workers.ingestion_worker import (
    make_session_factory_from_session,
    process_document_pipeline,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentSummary, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    source_url: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentSummary:
    """Upload a PDF, TXT, Markdown, or DOCX document and queue ingestion."""
    max_bytes = get_settings().max_upload_size_bytes
    raw_bytes = await file.read(max_bytes + 1)

    doc, payload = document_service.create_uploaded_document(
        db=db,
        user=current_user,
        filename=file.filename or "document.txt",
        raw_bytes=raw_bytes,
        title=title,
        source_url=source_url,
    )
    session_factory = make_session_factory_from_session(db)
    background_tasks.add_task(
        process_document_pipeline,
        document_id=doc.id,
        raw_bytes=payload,
        session_factory=session_factory,
    )
    return DocumentSummary.model_validate(doc)


@router.post("/text", response_model=DocumentSummary, status_code=status.HTTP_201_CREATED)
def ingest_pasted_text(
    payload: DocumentTextCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentSummary:
    """Ingest pasted plain text or markdown directly into the processing pipeline."""
    doc = document_service.create_text_document(db=db, user=current_user, payload=payload)
    session_factory = make_session_factory_from_session(db)
    background_tasks.add_task(
        process_document_pipeline,
        document_id=doc.id,
        raw_bytes=None,
        session_factory=session_factory,
    )
    return DocumentSummary.model_validate(doc)


@router.get("", response_model=List[DocumentSummary])
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[DocumentSummary]:
    """List all documents belonging to the authenticated user."""
    return document_service.list_user_documents(db=db, user=current_user)


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentDetail:
    """Fetch a single document's normalized content and extracted chunks."""
    return document_service.get_document_detail(
        db=db, user=current_user, document_id=document_id
    )


@router.post("/{document_id}/retry", response_model=DocumentSummary)
def retry_document_processing(
    document_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentSummary:
    """Retry or reprocess a failed or existing document."""
    doc = document_service.prepare_document_retry(
        db=db, user=current_user, document_id=document_id
    )
    session_factory = make_session_factory_from_session(db)
    background_tasks.add_task(
        process_document_pipeline,
        document_id=doc.id,
        raw_bytes=None,
        session_factory=session_factory,
    )
    return DocumentSummary.model_validate(doc)


@router.delete("/{document_id}", response_model=MessageResponse)
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a document and its associated chunks."""
    document_service.delete_user_document(
        db=db, user=current_user, document_id=document_id
    )
    return MessageResponse(detail="Document deleted")
