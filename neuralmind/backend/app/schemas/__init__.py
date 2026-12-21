"""Pydantic schema exports."""

from app.schemas.auth import LoginRequest, RefreshTokenRequest, RegisterRequest, TokenResponse
from app.schemas.common import HealthResponse, MessageResponse
from app.schemas.dashboard import ActivityRead, DashboardSummary, TopicCount
from app.schemas.document import (
    DocumentChunkRead,
    DocumentDetail,
    DocumentSummary,
    DocumentTextCreate,
)
from app.schemas.graph import (
    EntityCreate,
    EntityDetail,
    EntityRead,
    EntityUpdate,
    GraphSliceResponse,
    GraphStatsResponse,
    MergeCandidateRead,
    RelationshipCreate,
    RelationshipRead,
    RelationshipUpdate,
)
from app.schemas.note import NoteCreate, NoteRead, NoteUpdate
from app.schemas.user import UserRead, UserUpdate

__all__ = [
    "ActivityRead",
    "DashboardSummary",
    "DocumentChunkRead",
    "DocumentDetail",
    "DocumentSummary",
    "DocumentTextCreate",
    "EntityCreate",
    "EntityDetail",
    "EntityRead",
    "EntityUpdate",
    "GraphSliceResponse",
    "GraphStatsResponse",
    "HealthResponse",
    "LoginRequest",
    "MergeCandidateRead",
    "MessageResponse",
    "NoteCreate",
    "NoteRead",
    "NoteUpdate",
    "RefreshTokenRequest",
    "RegisterRequest",
    "RelationshipCreate",
    "RelationshipRead",
    "RelationshipUpdate",
    "TokenResponse",
    "TopicCount",
    "UserRead",
    "UserUpdate",
]
