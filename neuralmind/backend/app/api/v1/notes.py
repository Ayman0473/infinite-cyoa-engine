"""Personal notes API routes."""

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.note import NoteCreate, NoteRead, NoteUpdate
from app.services import note_service

router = APIRouter(prefix="/notes", tags=["notes"])


@router.get("", response_model=List[NoteRead])
def list_notes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[NoteRead]:
    """List all personal notes owned by the authenticated user."""
    notes = note_service.list_notes(db=db, user=current_user)
    return [NoteRead.model_validate(n) for n in notes]


@router.post("", response_model=NoteRead, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: NoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteRead:
    """Create a new personal note."""
    note = note_service.create_note(db=db, user=current_user, payload=payload)
    return NoteRead.model_validate(note)


@router.get("/{note_id}", response_model=NoteRead)
def get_note(
    note_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteRead:
    """Get a single personal note by ID."""
    note = note_service.get_note_or_404(db=db, user=current_user, note_id=note_id)
    return NoteRead.model_validate(note)


@router.patch("/{note_id}", response_model=NoteRead)
def update_note(
    note_id: str,
    payload: NoteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteRead:
    """Update a personal note."""
    note = note_service.update_note(
        db=db, user=current_user, note_id=note_id, payload=payload
    )
    return NoteRead.model_validate(note)


@router.delete("/{note_id}", response_model=MessageResponse)
def delete_note(
    note_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a personal note."""
    note_service.delete_note(db=db, user=current_user, note_id=note_id)
    return MessageResponse(detail="Note deleted")
