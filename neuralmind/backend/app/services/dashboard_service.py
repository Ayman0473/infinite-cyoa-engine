"""Workspace dashboard aggregation queries."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.chat import ActivityLog
from app.models.document import Document, DocumentChunk, ProcessingStatus
from app.models.knowledge import Entity, Note, Relationship
from app.models.user import User
from app.schemas.dashboard import ActivityRead, DashboardSummary, TopicCount
from app.services.document_service import list_user_documents


def get_dashboard_summary(db: Session, user: User) -> DashboardSummary:
    """Compute live workspace metrics, recent documents, and activity for `user`."""
    total_documents = int(
        db.scalar(
            select(func.count(Document.id)).where(Document.user_id == user.id)
        )
        or 0
    )
    completed_documents = int(
        db.scalar(
            select(func.count(Document.id)).where(
                Document.user_id == user.id,
                Document.processing_status == ProcessingStatus.COMPLETED.value,
            )
        )
        or 0
    )
    processing_documents = int(
        db.scalar(
            select(func.count(Document.id)).where(
                Document.user_id == user.id,
                Document.processing_status.in_(
                    [ProcessingStatus.PENDING.value, ProcessingStatus.PROCESSING.value]
                ),
            )
        )
        or 0
    )
    failed_documents = int(
        db.scalar(
            select(func.count(Document.id)).where(
                Document.user_id == user.id,
                Document.processing_status == ProcessingStatus.FAILED.value,
            )
        )
        or 0
    )
    total_chunks = int(
        db.scalar(
            select(func.count(DocumentChunk.id)).where(DocumentChunk.user_id == user.id)
        )
        or 0
    )
    total_entities = int(
        db.scalar(select(func.count(Entity.id)).where(Entity.user_id == user.id))
        or 0
    )
    total_relationships = int(
        db.scalar(
            select(func.count(Relationship.id)).where(Relationship.user_id == user.id)
        )
        or 0
    )
    total_notes = int(
        db.scalar(select(func.count(Note.id)).where(Note.user_id == user.id))
        or 0
    )

    recent_documents = list_user_documents(db, user)[:5]
    activities = db.scalars(
        select(ActivityLog)
        .where(ActivityLog.user_id == user.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(10)
    ).all()

    # Compute top connected entities via degree count in relationships table
    outgoing = (
        select(Relationship.source_entity_id.label("eid"))
        .where(Relationship.user_id == user.id)
    )
    incoming = (
        select(Relationship.target_entity_id.label("eid"))
        .where(Relationship.user_id == user.id)
    )
    all_edges = outgoing.union_all(incoming).subquery()
    top_rows = db.execute(
        select(
            Entity.id,
            Entity.name,
            Entity.entity_type,
            func.count(all_edges.c.eid).label("deg"),
        )
        .join(all_edges, Entity.id == all_edges.c.eid)
        .where(Entity.user_id == user.id)
        .group_by(Entity.id, Entity.name, Entity.entity_type)
        .order_by(func.count(all_edges.c.eid).desc())
        .limit(5)
    ).all()

    top_topics = [
        TopicCount(
            entity_id=row[0],
            name=row[1],
            entity_type=row[2],
            connection_count=int(row[3]),
        )
        for row in top_rows
    ]

    return DashboardSummary(
        total_documents=total_documents,
        completed_documents=completed_documents,
        processing_documents=processing_documents,
        failed_documents=failed_documents,
        total_chunks=total_chunks,
        total_entities=total_entities,
        total_relationships=total_relationships,
        total_notes=total_notes,
        recent_documents=recent_documents,
        recent_activity=[ActivityRead.model_validate(item) for item in activities],
        top_connected_topics=top_topics,
    )
