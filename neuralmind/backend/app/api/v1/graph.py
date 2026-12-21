"""Knowledge Graph REST API routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import MessageResponse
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
from app.services import graph_service

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("", response_model=GraphSliceResponse)
def get_graph(
    entity_type: Optional[str] = Query(default=None),
    document_id: Optional[str] = Query(default=None),
    relationship_type: Optional[str] = Query(default=None),
    extraction_method: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GraphSliceResponse:
    """Query a filtered and paginated slice of the knowledge graph."""
    return graph_service.get_graph_slice(
        db=db,
        user=current_user,
        entity_type=entity_type,
        document_id=document_id,
        relationship_type=relationship_type,
        extraction_method=extraction_method,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/stats", response_model=GraphStatsResponse)
def get_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GraphStatsResponse:
    """Return aggregate statistics for the user's knowledge graph."""
    return graph_service.get_graph_stats(db=db, user=current_user)


@router.get("/entities/{entity_id}", response_model=EntityDetail)
def get_entity(
    entity_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntityDetail:
    """Fetch full details, provenance documents, and relationships for one entity."""
    return graph_service.get_entity_detail(db=db, user=current_user, entity_id=entity_id)


@router.get("/entities/{entity_id}/neighbors", response_model=GraphSliceResponse)
def get_entity_neighbors(
    entity_id: str,
    depth: int = Query(default=1, ge=1, le=3),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GraphSliceResponse:
    """Load the k-hop neighborhood around a specific entity node."""
    return graph_service.get_entity_neighborhood(
        db=db, user=current_user, entity_id=entity_id, depth=depth, limit=limit
    )


@router.post("/entities", response_model=EntityRead, status_code=status.HTTP_201_CREATED)
def create_entity(
    payload: EntityCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntityRead:
    """Manually create a knowledge graph entity."""
    return graph_service.create_manual_entity(db=db, user=current_user, payload=payload)


@router.patch("/entities/{entity_id}", response_model=EntityRead)
def update_entity(
    entity_id: str,
    payload: EntityUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntityRead:
    """Manually edit a knowledge graph entity."""
    return graph_service.update_entity(
        db=db, user=current_user, entity_id=entity_id, payload=payload
    )


@router.delete("/entities/{entity_id}", response_model=MessageResponse)
def delete_entity(
    entity_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete an entity node and its relationships."""
    graph_service.delete_entity(db=db, user=current_user, entity_id=entity_id)
    return MessageResponse(detail="Entity deleted")


@router.post(
    "/relationships",
    response_model=RelationshipRead,
    status_code=status.HTTP_201_CREATED,
)
def create_relationship(
    payload: RelationshipCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RelationshipRead:
    """Manually create a relationship edge between two entities."""
    return graph_service.create_manual_relationship(
        db=db, user=current_user, payload=payload
    )


@router.patch("/relationships/{relationship_id}", response_model=RelationshipRead)
def update_relationship(
    relationship_id: str,
    payload: RelationshipUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RelationshipRead:
    """Edit an existing relationship edge."""
    return graph_service.update_relationship(
        db=db,
        user=current_user,
        relationship_id=relationship_id,
        payload=payload,
    )


@router.delete("/relationships/{relationship_id}", response_model=MessageResponse)
def delete_relationship(
    relationship_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a relationship edge."""
    graph_service.delete_relationship(
        db=db, user=current_user, relationship_id=relationship_id
    )
    return MessageResponse(detail="Relationship deleted")


@router.get("/merge-candidates", response_model=List[MergeCandidateRead])
def list_merge_candidates(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[MergeCandidateRead]:
    """List uncertain entity duplicate suggestions awaiting user review."""
    return graph_service.list_merge_candidates(db=db, user=current_user)


@router.post("/merge-candidates/{candidate_id}/approve", response_model=EntityRead)
def approve_merge_candidate(
    candidate_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntityRead:
    """Approve an entity merge suggestion and unify the two nodes."""
    return graph_service.approve_merge_candidate(
        db=db, user=current_user, candidate_id=candidate_id
    )


@router.post("/merge-candidates/{candidate_id}/reject", response_model=MessageResponse)
def reject_merge_candidate(
    candidate_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Reject a merge suggestion so both entities remain separate."""
    graph_service.reject_merge_candidate(
        db=db, user=current_user, candidate_id=candidate_id
    )
    return MessageResponse(detail="Merge candidate rejected")
