"""Pydantic schemas for workspace dashboard telemetry."""

from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict

from app.schemas.document import DocumentSummary


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    action: str
    target_type: str
    target_id: str
    summary: str
    created_at: datetime


class TopicCount(BaseModel):
    entity_id: str
    name: str
    entity_type: str
    connection_count: int


class DashboardSummary(BaseModel):
    total_documents: int
    completed_documents: int
    processing_documents: int
    failed_documents: int
    total_chunks: int
    total_entities: int
    total_relationships: int
    total_notes: int
    recent_documents: List[DocumentSummary]
    recent_activity: List[ActivityRead]
    top_connected_topics: List[TopicCount]
