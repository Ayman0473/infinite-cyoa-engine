"""Pydantic schemas for knowledge graph entities, relationships, and merge candidates."""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.ai.schemas import ALLOWED_ENTITY_TYPES, ALLOWED_RELATIONSHIP_TYPES
from app.models.knowledge import EntityType, ExtractionMethod


class EntityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    entity_type: str = Field(default=EntityType.CONCEPT.value)
    description: str = Field(default="", max_length=2000)
    aliases: List[str] = Field(default_factory=list)


class EntityUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    entity_type: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=2000)
    aliases: Optional[List[str]] = None


class EntityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    normalized_name: str
    description: str
    entity_type: str
    aliases: List[str]
    degree: int = 0
    document_count: int = 0
    created_at: datetime
    updated_at: datetime


class RelationshipCreate(BaseModel):
    source_entity_id: str
    target_entity_id: str
    relationship_type: str = Field(default="RELATED_TO")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    supporting_text: str = Field(default="", max_length=2000)
    extraction_method: str = Field(default=ExtractionMethod.MANUAL.value)
    source_document_id: Optional[str] = None


class RelationshipUpdate(BaseModel):
    relationship_type: Optional[str] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    supporting_text: Optional[str] = Field(default=None, max_length=2000)
    extraction_method: Optional[str] = None


class RelationshipRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_entity_id: str
    source_entity_name: str = ""
    target_entity_id: str
    target_entity_name: str = ""
    relationship_type: str
    confidence: float
    supporting_text: str
    extraction_method: str
    source_document_id: Optional[str] = None
    source_document_title: Optional[str] = None
    created_at: datetime


class EntitySourceDocument(BaseModel):
    document_id: str
    title: str
    file_type: str
    mention_count: int


class EntityLinkedNote(BaseModel):
    note_id: str
    title: str
    updated_at: datetime


class EntityDetail(EntityRead):
    source_documents: List[EntitySourceDocument] = Field(default_factory=list)
    outgoing_relationships: List[RelationshipRead] = Field(default_factory=list)
    incoming_relationships: List[RelationshipRead] = Field(default_factory=list)
    connected_entities: List[EntityRead] = Field(default_factory=list)
    related_notes: List[EntityLinkedNote] = Field(default_factory=list)


class GraphSliceResponse(BaseModel):
    nodes: List[EntityRead]
    edges: List[RelationshipRead]
    total_nodes: int
    total_edges: int
    limit: int
    offset: int


class GraphStatsResponse(BaseModel):
    total_nodes: int
    total_edges: int
    explicit_edges: int
    inferred_edges: int
    manual_edges: int
    pending_merge_candidates: int
    entity_type_counts: Dict[str, int]
    relationship_type_counts: Dict[str, int]
    supported_entity_types: List[str] = Field(default_factory=lambda: sorted(ALLOWED_ENTITY_TYPES))
    supported_relationship_types: List[str] = Field(
        default_factory=lambda: sorted(ALLOWED_RELATIONSHIP_TYPES)
    )


class MergeCandidateRead(BaseModel):
    id: str
    source_entity: EntityRead
    target_entity: EntityRead
    similarity_score: float
    reason: str
    status: str
    created_at: datetime
