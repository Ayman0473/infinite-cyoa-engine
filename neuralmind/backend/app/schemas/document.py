"""Pydantic schemas for documents and chunks."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DocumentChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    content: str
    token_count: int
    has_embedding: bool = False
    created_at: datetime


class DocumentTextCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=2_000_000)
    source_url: Optional[str] = Field(default=None, max_length=1024)


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    filename: str
    file_type: str
    file_size_bytes: int
    processing_status: str
    error_message: Optional[str] = None
    chunk_count: int = 0
    entity_count: int = 0
    relationship_count: int = 0
    source_url: Optional[str] = None
    processed_at: Optional[datetime] = None
    created_at: datetime


class DocumentDetail(DocumentSummary):
    content: str
    chunks: List[DocumentChunkRead] = Field(default_factory=list)
