"""Knowledge graph persistence, querying, filtering, and manual editing service."""

from collections import Counter
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.ai.schemas import (
    ALLOWED_ENTITY_TYPES,
    ALLOWED_RELATIONSHIP_TYPES,
    ExtractionResult,
)
from app.core.exceptions import ConflictError, NeuralMindError, NotFoundError
from app.embeddings.provider import get_embedding_provider
from app.graph.engine import (
    build_user_graph,
    compute_node_degrees,
    get_neighborhood_node_ids,
)
from app.models.chat import ActivityLog
from app.models.document import Document
from app.models.knowledge import (
    Entity,
    EntityDocumentLink,
    EntityMergeCandidate,
    EntityType,
    ExtractionMethod,
    MergeCandidateStatus,
    Note,
    Relationship,
)
from app.models.user import User
from app.schemas.graph import (
    EntityCreate,
    EntityDetail,
    EntityLinkedNote,
    EntityRead,
    EntitySourceDocument,
    EntityUpdate,
    GraphSliceResponse,
    GraphStatsResponse,
    MergeCandidateRead,
    RelationshipCreate,
    RelationshipRead,
    RelationshipUpdate,
)
from app.services.entity_normalization import (
    merge_entities,
    normalize_entity_name,
    resolve_or_create_entity,
)


def clear_document_graph_contributions(db: Session, document: Document) -> None:
    """Remove graph edges and document links sourced exclusively from `document`."""
    db.execute(
        delete(Relationship).where(
            Relationship.user_id == document.user_id,
            Relationship.source_document_id == document.id,
        )
    )
    db.execute(
        delete(EntityDocumentLink).where(
            EntityDocumentLink.document_id == document.id
        )
    )
    document.entity_count = 0
    document.relationship_count = 0
    db.add(document)
    db.flush()


def persist_extraction_for_document(
    db: Session,
    document: Document,
    extraction: ExtractionResult,
) -> Tuple[int, int]:
    """Persist extracted entities, document provenance links, and relationships."""
    clear_document_graph_contributions(db, document)

    resolved_by_name: Dict[str, Entity] = {}
    doc_entity_ids: set[str] = set()

    for extracted in extraction.entities:
        entity, _created = resolve_or_create_entity(
            db=db,
            user_id=document.user_id,
            name=extracted.name,
            entity_type=extracted.entity_type,
            description=extracted.description,
            aliases=extracted.aliases,
        )
        resolved_by_name[extracted.name.strip().lower()] = entity
        for alias in extracted.aliases:
            resolved_by_name[alias.strip().lower()] = entity
        doc_entity_ids.add(entity.id)

        link = db.scalar(
            select(EntityDocumentLink).where(
                EntityDocumentLink.entity_id == entity.id,
                EntityDocumentLink.document_id == document.id,
            )
        )
        if link is None:
            db.add(
                EntityDocumentLink(
                    entity_id=entity.id,
                    document_id=document.id,
                    mention_count=1,
                )
            )
        else:
            link.mention_count += 1
            db.add(link)

    rel_count = 0
    seen_doc_edges: set[tuple[str, str, str]] = set()
    for rel in extraction.relationships:
        src_entity = resolved_by_name.get(rel.source_name.strip().lower())
        if src_entity is None:
            src_entity, _ = resolve_or_create_entity(
                db=db,
                user_id=document.user_id,
                name=rel.source_name,
                entity_type=EntityType.CONCEPT.value,
            )
            resolved_by_name[rel.source_name.strip().lower()] = src_entity
            doc_entity_ids.add(src_entity.id)
            _ensure_doc_link(db, src_entity.id, document.id)

        tgt_entity = resolved_by_name.get(rel.target_name.strip().lower())
        if tgt_entity is None:
            tgt_entity, _ = resolve_or_create_entity(
                db=db,
                user_id=document.user_id,
                name=rel.target_name,
                entity_type=EntityType.CONCEPT.value,
            )
            resolved_by_name[rel.target_name.strip().lower()] = tgt_entity
            doc_entity_ids.add(tgt_entity.id)
            _ensure_doc_link(db, tgt_entity.id, document.id)

        if src_entity.id == tgt_entity.id:
            continue

        edge_key = (src_entity.id, tgt_entity.id, rel.relationship_type)
        if edge_key in seen_doc_edges:
            continue
        seen_doc_edges.add(edge_key)

        db.add(
            Relationship(
                user_id=document.user_id,
                source_entity_id=src_entity.id,
                target_entity_id=tgt_entity.id,
                relationship_type=rel.relationship_type,
                confidence=rel.confidence,
                supporting_text=rel.supporting_text,
                extraction_method=rel.extraction_method,
                source_document_id=document.id,
            )
        )
        rel_count += 1

    document.entity_count = len(doc_entity_ids)
    document.relationship_count = rel_count
    db.add(document)
    db.flush()
    return len(doc_entity_ids), rel_count


def _ensure_doc_link(db: Session, entity_id: str, document_id: str) -> None:
    link = db.scalar(
        select(EntityDocumentLink).where(
            EntityDocumentLink.entity_id == entity_id,
            EntityDocumentLink.document_id == document_id,
        )
    )
    if link is None:
        db.add(
            EntityDocumentLink(
                entity_id=entity_id,
                document_id=document_id,
                mention_count=1,
            )
        )


def _validate_entity_type(value: str) -> str:
    if value not in ALLOWED_ENTITY_TYPES:
        raise NeuralMindError(
            f"Invalid entity_type '{value}'. Allowed: {sorted(ALLOWED_ENTITY_TYPES)}",
            status_code=400,
        )
    return value


def _validate_relationship_type(value: str) -> str:
    normalized = value.strip().upper().replace(" ", "_")
    if normalized not in ALLOWED_RELATIONSHIP_TYPES:
        raise NeuralMindError(
            f"Invalid relationship_type '{value}'. Allowed: {sorted(ALLOWED_RELATIONSHIP_TYPES)}",
            status_code=400,
        )
    return normalized


def _validate_extraction_method(value: str) -> str:
    allowed = {m.value for m in ExtractionMethod}
    if value not in allowed:
        raise NeuralMindError(
            f"Invalid extraction_method '{value}'. Allowed: {sorted(allowed)}",
            status_code=400,
        )
    return value


def _load_doc_counts_map(db: Session, entity_ids: List[str]) -> Dict[str, int]:
    if not entity_ids:
        return {}
    rows = db.execute(
        select(EntityDocumentLink.entity_id, func.count(EntityDocumentLink.id))
        .where(EntityDocumentLink.entity_id.in_(entity_ids))
        .group_by(EntityDocumentLink.entity_id)
    ).all()
    return {row[0]: int(row[1]) for row in rows}


def _to_entity_read(
    entity: Entity,
    degree: int = 0,
    document_count: int = 0,
) -> EntityRead:
    return EntityRead(
        id=entity.id,
        name=entity.name,
        normalized_name=entity.normalized_name,
        description=entity.description,
        entity_type=entity.entity_type,
        aliases=list(entity.aliases or []),
        degree=degree,
        document_count=document_count,
        created_at=entity.created_at,
        updated_at=entity.updated_at,
    )


def _to_relationship_read(
    rel: Relationship,
    entity_names: Dict[str, str],
    doc_titles: Dict[str, str],
) -> RelationshipRead:
    return RelationshipRead(
        id=rel.id,
        source_entity_id=rel.source_entity_id,
        source_entity_name=entity_names.get(rel.source_entity_id, ""),
        target_entity_id=rel.target_entity_id,
        target_entity_name=entity_names.get(rel.target_entity_id, ""),
        relationship_type=rel.relationship_type,
        confidence=rel.confidence,
        supporting_text=rel.supporting_text,
        extraction_method=rel.extraction_method,
        source_document_id=rel.source_document_id,
        source_document_title=doc_titles.get(rel.source_document_id, None)
        if rel.source_document_id
        else None,
        created_at=rel.created_at,
    )


def get_graph_slice(
    db: Session,
    user: User,
    entity_type: Optional[str] = None,
    document_id: Optional[str] = None,
    relationship_type: Optional[str] = None,
    extraction_method: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> GraphSliceResponse:
    """Return a filtered, paginated slice of the user's knowledge graph."""
    all_entities = list(
        db.scalars(select(Entity).where(Entity.user_id == user.id)).all()
    )
    all_rels = list(
        db.scalars(select(Relationship).where(Relationship.user_id == user.id)).all()
    )

    nx_graph = build_user_graph(all_entities, all_rels)
    degrees = compute_node_degrees(nx_graph)

    doc_entity_ids: Optional[set[str]] = None
    if document_id:
        doc_entity_ids = set(
            db.scalars(
                select(EntityDocumentLink.entity_id).where(
                    EntityDocumentLink.document_id == document_id
                )
            ).all()
        )

    allowed_entity_types = (
        {t.strip() for t in entity_type.split(",") if t.strip()}
        if entity_type
        else None
    )
    allowed_rel_types = (
        {t.strip() for t in relationship_type.split(",") if t.strip()}
        if relationship_type
        else None
    )

    search_q = search.strip().lower() if search else ""
    filtered_entities: List[Entity] = []
    for entity in all_entities:
        if allowed_entity_types is not None and entity.entity_type not in allowed_entity_types:
            continue
        if doc_entity_ids is not None and entity.id not in doc_entity_ids:
            continue
        if search_q:
            aliases_joined = " ".join(entity.aliases or []).lower()
            if (
                search_q not in entity.name.lower()
                and search_q not in entity.description.lower()
                and search_q not in aliases_joined
            ):
                continue
        filtered_entities.append(entity)

    filtered_entities.sort(key=lambda e: (-degrees.get(e.id, 0), e.name.lower()))
    total_nodes = len(filtered_entities)
    page_entities = filtered_entities[offset : offset + limit]
    page_node_ids = {e.id for e in page_entities}

    filtered_rels: List[Relationship] = []
    for rel in all_rels:
        if rel.source_entity_id not in page_node_ids or rel.target_entity_id not in page_node_ids:
            continue
        if allowed_rel_types is not None and rel.relationship_type not in allowed_rel_types:
            continue
        if extraction_method and rel.extraction_method != extraction_method:
            continue
        if document_id and rel.source_document_id and rel.source_document_id != document_id:
            continue
        filtered_rels.append(rel)

    doc_counts = _load_doc_counts_map(db, [e.id for e in page_entities])
    entity_names = {e.id: e.name for e in all_entities}
    doc_ids = {r.source_document_id for r in filtered_rels if r.source_document_id}
    doc_titles = _load_doc_titles_map(db, doc_ids)

    return GraphSliceResponse(
        nodes=[
            _to_entity_read(e, degrees.get(e.id, 0), doc_counts.get(e.id, 0))
            for e in page_entities
        ],
        edges=[_to_relationship_read(r, entity_names, doc_titles) for r in filtered_rels],
        total_nodes=total_nodes,
        total_edges=len(filtered_rels),
        limit=limit,
        offset=offset,
    )


def get_entity_neighborhood(
    db: Session,
    user: User,
    entity_id: str,
    depth: int = 1,
    limit: int = 50,
) -> GraphSliceResponse:
    """Return k-hop neighborhood subgraph centered around `entity_id`."""
    get_entity_or_404(db, user, entity_id)
    all_entities = list(
        db.scalars(select(Entity).where(Entity.user_id == user.id)).all()
    )
    all_rels = list(
        db.scalars(select(Relationship).where(Relationship.user_id == user.id)).all()
    )

    nx_graph = build_user_graph(all_entities, all_rels)
    degrees = compute_node_degrees(nx_graph)
    sub_ids = get_neighborhood_node_ids(nx_graph, entity_id, depth=depth, limit=limit)

    entity_map = {e.id: e for e in all_entities}
    sub_entities = [entity_map[eid] for eid in sub_ids if eid in entity_map]
    sub_entities.sort(key=lambda e: (0 if e.id == entity_id else 1, -degrees.get(e.id, 0)))

    sub_rels = [
        r
        for r in all_rels
        if r.source_entity_id in sub_ids and r.target_entity_id in sub_ids
    ]

    doc_counts = _load_doc_counts_map(db, [e.id for e in sub_entities])
    entity_names = {e.id: e.name for e in all_entities}
    doc_titles = _load_doc_titles_map(
        db, {r.source_document_id for r in sub_rels if r.source_document_id}
    )

    return GraphSliceResponse(
        nodes=[
            _to_entity_read(e, degrees.get(e.id, 0), doc_counts.get(e.id, 0))
            for e in sub_entities
        ],
        edges=[_to_relationship_read(r, entity_names, doc_titles) for r in sub_rels],
        total_nodes=len(sub_entities),
        total_edges=len(sub_rels),
        limit=limit,
        offset=0,
    )


def get_entity_or_404(db: Session, user: User, entity_id: str) -> Entity:
    entity = db.scalar(
        select(Entity).where(Entity.id == entity_id, Entity.user_id == user.id)
    )
    if entity is None:
        raise NotFoundError("Entity not found")
    return entity


def get_entity_detail(db: Session, user: User, entity_id: str) -> EntityDetail:
    """Fetch complete entity details, provenance documents, relationships, and related notes."""
    entity = get_entity_or_404(db, user, entity_id)

    doc_rows = db.execute(
        select(Document, EntityDocumentLink.mention_count)
        .join(EntityDocumentLink, Document.id == EntityDocumentLink.document_id)
        .where(
            EntityDocumentLink.entity_id == entity.id,
            Document.user_id == user.id,
        )
        .order_by(EntityDocumentLink.mention_count.desc())
    ).all()
    source_docs = [
        EntitySourceDocument(
            document_id=doc.id,
            title=doc.title,
            file_type=doc.file_type,
            mention_count=int(mentions),
        )
        for doc, mentions in doc_rows
    ]

    outgoing = list(
        db.scalars(
            select(Relationship).where(
                Relationship.user_id == user.id,
                Relationship.source_entity_id == entity.id,
            )
        ).all()
    )
    incoming = list(
        db.scalars(
            select(Relationship).where(
                Relationship.user_id == user.id,
                Relationship.target_entity_id == entity.id,
            )
        ).all()
    )

    neighbor_ids = {
        r.target_entity_id for r in outgoing
    } | {r.source_entity_id for r in incoming}
    neighbor_entities = (
        list(
            db.scalars(
                select(Entity).where(
                    Entity.user_id == user.id, Entity.id.in_(neighbor_ids)
                )
            ).all()
        )
        if neighbor_ids
        else []
    )
    entity_names = {entity.id: entity.name} | {e.id: e.name for e in neighbor_entities}
    doc_titles = _load_doc_titles_map(
        db,
        {r.source_document_id for r in outgoing + incoming if r.source_document_id},
    )

    # Related notes: linked to any source doc OR mentioning entity name
    source_doc_ids = [sd.document_id for sd in source_docs]
    notes_stmt = select(Note).where(Note.user_id == user.id)
    user_notes = list(db.scalars(notes_stmt).all())
    related_notes = [
        EntityLinkedNote(note_id=n.id, title=n.title, updated_at=n.updated_at)
        for n in user_notes
        if (n.linked_document_id and n.linked_document_id in source_doc_ids)
        or entity.name.lower() in n.title.lower()
        or entity.name.lower() in n.content.lower()
    ][:10]

    neighbor_doc_counts = _load_doc_counts_map(db, [e.id for e in neighbor_entities])
    base = _to_entity_read(
        entity,
        degree=len(outgoing) + len(incoming),
        document_count=len(source_docs),
    )

    return EntityDetail(
        **base.model_dump(),
        source_documents=source_docs,
        outgoing_relationships=[
            _to_relationship_read(r, entity_names, doc_titles) for r in outgoing
        ],
        incoming_relationships=[
            _to_relationship_read(r, entity_names, doc_titles) for r in incoming
        ],
        connected_entities=[
            _to_entity_read(e, degree=0, document_count=neighbor_doc_counts.get(e.id, 0))
            for e in neighbor_entities
        ],
        related_notes=related_notes,
    )


def create_manual_entity(db: Session, user: User, payload: EntityCreate) -> EntityRead:
    """Manually add a knowledge graph node."""
    entity_type = _validate_entity_type(payload.entity_type)
    norm_name = normalize_entity_name(payload.name)
    existing = db.scalar(
        select(Entity).where(
            Entity.user_id == user.id, Entity.normalized_name == norm_name
        )
    )
    if existing is not None:
        raise ConflictError(f"An entity named '{existing.name}' already exists.")

    vector = get_embedding_provider().embed_query(
        f"{payload.name}. {payload.description}".strip()
    )
    entity = Entity(
        user_id=user.id,
        name=payload.name.strip(),
        normalized_name=norm_name,
        description=payload.description.strip(),
        entity_type=entity_type,
        aliases=[a.strip() for a in payload.aliases if a.strip()],
        embedding=vector,
    )
    db.add(entity)
    db.flush()
    db.add(
        ActivityLog(
            user_id=user.id,
            action="entity_created",
            target_type="entity",
            target_id=entity.id,
            summary=f"Created entity '{entity.name}'.",
        )
    )
    db.commit()
    db.refresh(entity)
    return _to_entity_read(entity)


def update_entity(
    db: Session, user: User, entity_id: str, payload: EntityUpdate
) -> EntityRead:
    """Edit an existing entity's name, type, description, or aliases."""
    entity = get_entity_or_404(db, user, entity_id)
    fields = payload.model_fields_set

    if "name" in fields and payload.name is not None:
        new_norm = normalize_entity_name(payload.name)
        conflict = db.scalar(
            select(Entity).where(
                Entity.user_id == user.id,
                Entity.normalized_name == new_norm,
                Entity.id != entity.id,
            )
        )
        if conflict is not None:
            raise ConflictError(f"Another entity '{conflict.name}' uses that normalized name.")
        entity.name = payload.name.strip()
        entity.normalized_name = new_norm
    if "entity_type" in fields and payload.entity_type is not None:
        entity.entity_type = _validate_entity_type(payload.entity_type)
    if "description" in fields and payload.description is not None:
        entity.description = payload.description.strip()
    if "aliases" in fields and payload.aliases is not None:
        entity.aliases = [a.strip() for a in payload.aliases if a.strip()]

    entity.embedding = get_embedding_provider().embed_query(
        f"{entity.name}. {entity.description}".strip()
    )
    db.add(entity)
    db.commit()
    db.refresh(entity)
    return _to_entity_read(entity)


def delete_entity(db: Session, user: User, entity_id: str) -> None:
    """Delete an entity and its incident relationships."""
    entity = get_entity_or_404(db, user, entity_id)
    db.delete(entity)
    db.commit()


def create_manual_relationship(
    db: Session, user: User, payload: RelationshipCreate
) -> RelationshipRead:
    """Manually create a relationship edge between two user-owned entities."""
    if payload.source_entity_id == payload.target_entity_id:
        raise NeuralMindError("Self-referential relationships are not allowed.", status_code=400)

    src = get_entity_or_404(db, user, payload.source_entity_id)
    tgt = get_entity_or_404(db, user, payload.target_entity_id)
    rel_type = _validate_relationship_type(payload.relationship_type)
    method = _validate_extraction_method(payload.extraction_method)

    doc_title: Optional[str] = None
    if payload.source_document_id:
        doc = db.scalar(
            select(Document).where(
                Document.id == payload.source_document_id,
                Document.user_id == user.id,
            )
        )
        if doc is None:
            raise NotFoundError("Source document not found")
        doc_title = doc.title

    rel = Relationship(
        user_id=user.id,
        source_entity_id=src.id,
        target_entity_id=tgt.id,
        relationship_type=rel_type,
        confidence=payload.confidence,
        supporting_text=payload.supporting_text.strip(),
        extraction_method=method,
        source_document_id=payload.source_document_id,
    )
    db.add(rel)
    db.flush()
    db.add(
        ActivityLog(
            user_id=user.id,
            action="relationship_created",
            target_type="relationship",
            target_id=rel.id,
            summary=f"Linked '{src.name}' -[{rel_type}]-> '{tgt.name}'.",
        )
    )
    db.commit()
    db.refresh(rel)
    return _to_relationship_read(
        rel,
        {src.id: src.name, tgt.id: tgt.name},
        {payload.source_document_id: doc_title} if payload.source_document_id and doc_title else {},
    )


def update_relationship(
    db: Session, user: User, relationship_id: str, payload: RelationshipUpdate
) -> RelationshipRead:
    """Update a relationship's type, confidence, supporting text, or method."""
    rel = db.scalar(
        select(Relationship).where(
            Relationship.id == relationship_id, Relationship.user_id == user.id
        )
    )
    if rel is None:
        raise NotFoundError("Relationship not found")

    fields = payload.model_fields_set
    if "relationship_type" in fields and payload.relationship_type is not None:
        rel.relationship_type = _validate_relationship_type(payload.relationship_type)
    if "confidence" in fields and payload.confidence is not None:
        rel.confidence = payload.confidence
    if "supporting_text" in fields and payload.supporting_text is not None:
        rel.supporting_text = payload.supporting_text.strip()
    if "extraction_method" in fields and payload.extraction_method is not None:
        rel.extraction_method = _validate_extraction_method(payload.extraction_method)

    db.add(rel)
    db.commit()
    db.refresh(rel)

    src = db.get(Entity, rel.source_entity_id)
    tgt = db.get(Entity, rel.target_entity_id)
    names = {}
    if src:
        names[src.id] = src.name
    if tgt:
        names[tgt.id] = tgt.name
    doc_titles = (
        _load_doc_titles_map(db, {rel.source_document_id})
        if rel.source_document_id
        else {}
    )
    return _to_relationship_read(rel, names, doc_titles)


def delete_relationship(db: Session, user: User, relationship_id: str) -> None:
    """Delete a relationship edge."""
    rel = db.scalar(
        select(Relationship).where(
            Relationship.id == relationship_id, Relationship.user_id == user.id
        )
    )
    if rel is None:
        raise NotFoundError("Relationship not found")
    db.delete(rel)
    db.commit()


def list_merge_candidates(db: Session, user: User) -> List[MergeCandidateRead]:
    """List pending ambiguous entity duplicate candidates for user review."""
    candidates = list(
        db.scalars(
            select(EntityMergeCandidate)
            .where(
                EntityMergeCandidate.user_id == user.id,
                EntityMergeCandidate.status == MergeCandidateStatus.PENDING.value,
            )
            .order_by(EntityMergeCandidate.similarity_score.desc())
        ).all()
    )
    results: List[MergeCandidateRead] = []
    for cand in candidates:
        src = db.get(Entity, cand.source_entity_id)
        tgt = db.get(Entity, cand.target_entity_id)
        if src is None or tgt is None:
            continue
        results.append(
            MergeCandidateRead(
                id=cand.id,
                source_entity=_to_entity_read(src),
                target_entity=_to_entity_read(tgt),
                similarity_score=cand.similarity_score,
                reason=cand.reason,
                status=cand.status,
                created_at=cand.created_at,
            )
        )
    return results


def approve_merge_candidate(db: Session, user: User, candidate_id: str) -> EntityRead:
    """Approve an uncertain merge candidate, merging source into target entity."""
    cand = db.scalar(
        select(EntityMergeCandidate).where(
            EntityMergeCandidate.id == candidate_id,
            EntityMergeCandidate.user_id == user.id,
        )
    )
    if cand is None:
        raise NotFoundError("Merge candidate not found")
    if cand.status != MergeCandidateStatus.PENDING.value:
        raise ConflictError("Merge candidate has already been reviewed")

    src = get_entity_or_404(db, user, cand.source_entity_id)
    tgt = get_entity_or_404(db, user, cand.target_entity_id)
    merged = merge_entities(db, user.id, source_entity=src, target_entity=tgt)
    db.add(
        ActivityLog(
            user_id=user.id,
            action="entities_merged",
            target_type="entity",
            target_id=merged.id,
            summary=f"Merged entity '{src.name}' into '{merged.name}'.",
        )
    )
    db.commit()
    db.refresh(merged)
    return _to_entity_read(merged)


def reject_merge_candidate(db: Session, user: User, candidate_id: str) -> None:
    """Reject a suggested merge so the two entities stay distinct."""
    cand = db.scalar(
        select(EntityMergeCandidate).where(
            EntityMergeCandidate.id == candidate_id,
            EntityMergeCandidate.user_id == user.id,
        )
    )
    if cand is None:
        raise NotFoundError("Merge candidate not found")
    cand.status = MergeCandidateStatus.REJECTED.value
    db.add(cand)
    db.commit()


def get_graph_stats(db: Session, user: User) -> GraphStatsResponse:
    """Return aggregate node/edge counts and breakdowns by category and method."""
    entities = list(
        db.scalars(select(Entity).where(Entity.user_id == user.id)).all()
    )
    rels = list(
        db.scalars(select(Relationship).where(Relationship.user_id == user.id)).all()
    )
    pending_merges = int(
        db.scalar(
            select(func.count(EntityMergeCandidate.id)).where(
                EntityMergeCandidate.user_id == user.id,
                EntityMergeCandidate.status == MergeCandidateStatus.PENDING.value,
            )
        )
        or 0
    )

    entity_types = Counter(e.entity_type for e in entities)
    rel_types = Counter(r.relationship_type for r in rels)
    methods = Counter(r.extraction_method for r in rels)

    return GraphStatsResponse(
        total_nodes=len(entities),
        total_edges=len(rels),
        explicit_edges=methods.get(ExtractionMethod.EXPLICIT.value, 0),
        inferred_edges=methods.get(ExtractionMethod.INFERRED.value, 0),
        manual_edges=methods.get(ExtractionMethod.MANUAL.value, 0),
        pending_merge_candidates=pending_merges,
        entity_type_counts=dict(entity_types),
        relationship_type_counts=dict(rel_types),
    )


def _load_doc_titles_map(db: Session, doc_ids: set[str]) -> Dict[str, str]:
    if not doc_ids:
        return {}
    rows = db.execute(
        select(Document.id, Document.title).where(Document.id.in_(doc_ids))
    ).all()
    return {row[0]: row[1] for row in rows}
