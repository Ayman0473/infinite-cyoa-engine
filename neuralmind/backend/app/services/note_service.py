"""Personal notes CRUD service with strict per-user isolation."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.chat import ActivityLog
from app.models.document import Document
from app.models.knowledge import Note
from app.models.user import User
from app.schemas.note import NoteCreate, NoteUpdate


def _validate_linked_document(
    db: Session, user: User, linked_document_id: Optional[str]
) -> Optional[str]:
    if not linked_document_id:
        return None
    doc = db.scalar(
        select(Document).where(
            Document.id == linked_document_id, Document.user_id == user.id
        )
    )
    if doc is None:
        raise NotFoundError("Linked document not found")
    return doc.id


def create_note(db: Session, user: User, payload: NoteCreate) -> Note:
    """Create a new personal note owned by `user`."""
    linked_id = _validate_linked_document(db, user, payload.linked_document_id)
    note = Note(
        user_id=user.id,
        title=payload.title.strip(),
        content=payload.content,
        linked_document_id=linked_id,
    )
    db.add(note)
    db.flush()
    db.add(
        ActivityLog(
            user_id=user.id,
            action="note_created",
            target_type="note",
            target_id=note.id,
            summary=f"Created note '{note.title}'.",
        )
    )
    db.commit()
    db.refresh(note)
    return note


def list_notes(db: Session, user: User) -> List[Note]:
    """Return all notes belonging to `user`, ordered by most recently updated."""
    return list(
        db.scalars(
            select(Note)
            .where(Note.user_id == user.id)
            .order_by(Note.updated_at.desc())
        ).all()
    )


def get_note_or_404(db: Session, user: User, note_id: str) -> Note:
    """Return a single note owned by `user` or raise 404."""
    note = db.scalar(
        select(Note).where(Note.id == note_id, Note.user_id == user.id)
    )
    if note is None:
        raise NotFoundError("Note not found")
    return note


def update_note(db: Session, user: User, note_id: str, payload: NoteUpdate) -> Note:
    """Update fields on a user's note."""
    note = get_note_or_404(db, user, note_id)
    fields_set = payload.model_fields_set

    if "title" in fields_set and payload.title is not None:
        note.title = payload.title.strip()
    if "content" in fields_set and payload.content is not None:
        note.content = payload.content
    if "linked_document_id" in fields_set:
        note.linked_document_id = _validate_linked_document(
            db, user, payload.linked_document_id
        )

    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def delete_note(db: Session, user: User, note_id: str) -> None:
    """Delete a user's note."""
    note = get_note_or_404(db, user, note_id)
    db.delete(note)
    db.commit()
