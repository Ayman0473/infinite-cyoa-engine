"""Knowledge graph ORM models: entities, relationships, merge candidates, notes."""

from datetime import datetime
from enum import Enum
from typing import List, Optional

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.database.types import VectorType

_EMBED_DIM = get_settings().embedding_dimension


class EntityType(str, Enum):
    """Supported semantic categories for knowledge graph nodes."""

    CONCEPT = "Concept"
    TECHNOLOGY = "Technology"
    PERSON = "Person"
    ORGANIZATION = "Organization"
    LOCATION = "Location"
    EVENT = "Event"
    RESEARCH_TOPIC = "ResearchTopic"
    SCIENTIFIC_TERM = "ScientificTerm"


class ExtractionMethod(str, Enum):
    """How a relationship was created."""

    EXPLICIT = "explicit"
    INFERRED = "inferred"
    MANUAL = "manual"


class MergeCandidateStatus(str, Enum):
    """Review status for uncertain entity duplicate suggestions."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Entity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Knowledge graph node representing a concept, person, technology, etc."""

    __tablename__ = "entities"
    __table_args__ = (
        UniqueConstraint("user_id", "normalized_name", name="uq_entity_user_norm_name"),
        Index("ix_entities_user_type", "user_id", "entity_type"),
    )

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    entity_type: Mapped[str] = mapped_column(
        String(64), default=EntityType.CONCEPT.value, nullable=False, index=True
    )
    aliases: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    embedding: Mapped[Optional[List[float]]] = mapped_column(VectorType(_EMBED_DIM), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    user = relationship("User", back_populates="entities")
    document_links = relationship(
        "EntityDocumentLink", back_populates="entity", cascade="all, delete-orphan"
    )
    outgoing_relationships = relationship(
        "Relationship",
        foreign_keys="Relationship.source_entity_id",
        back_populates="source_entity",
        cascade="all, delete-orphan",
    )
    incoming_relationships = relationship(
        "Relationship",
        foreign_keys="Relationship.target_entity_id",
        back_populates="target_entity",
        cascade="all, delete-orphan",
    )


class EntityDocumentLink(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks which source documents contributed to an entity."""

    __tablename__ = "entity_documents"
    __table_args__ = (
        UniqueConstraint("entity_id", "document_id", name="uq_entity_document"),
    )

    entity_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mention_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    entity = relationship("Entity", back_populates="document_links")
    document = relationship("Document", back_populates="entity_links")


class EntityMergeCandidate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Ambiguous entity duplicate pair queued for user review."""

    __tablename__ = "entity_merge_candidates"
    __table_args__ = (
        Index("ix_merge_candidates_user_status", "user_id", "status"),
    )

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_entity_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    target_entity_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False
    )
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=MergeCandidateStatus.PENDING.value, nullable=False
    )


class Relationship(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Directed edge between two entities with provenance and confidence."""

    __tablename__ = "relationships"
    __table_args__ = (
        Index("ix_relationships_user_type", "user_id", "relationship_type"),
        Index("ix_relationships_pair", "source_entity_id", "target_entity_id"),
    )

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_entity_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_entity_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)
    supporting_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extraction_method: Mapped[str] = mapped_column(
        String(32), default=ExtractionMethod.EXPLICIT.value, nullable=False, index=True
    )
    source_document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True
    )

    user = relationship("User", back_populates="relationships")
    source_entity = relationship(
        "Entity", foreign_keys=[source_entity_id], back_populates="outgoing_relationships"
    )
    target_entity = relationship(
        "Entity", foreign_keys=[target_entity_id], back_populates="incoming_relationships"
    )
    source_document = relationship("Document", back_populates="relationships")


class Note(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Personal markdown note authored by the user."""

    __tablename__ = "notes"
    __table_args__ = (Index("ix_notes_user_updated", "user_id", "updated_at"),)

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    linked_document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    user = relationship("User", back_populates="notes")
