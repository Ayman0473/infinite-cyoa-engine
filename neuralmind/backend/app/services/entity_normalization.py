"""Entity normalization, conservative deduplication, and ambiguous merge review."""

import re
from difflib import SequenceMatcher
from typing import Iterable, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.embeddings.provider import cosine_similarity, get_embedding_provider
from app.models.knowledge import (
    Entity,
    EntityDocumentLink,
    EntityMergeCandidate,
    MergeCandidateStatus,
    Relationship,
)

# High-confidence acronym/initialism helper for unambiguous canonicalization
_PUNCT_STRIP_RE = re.compile(r"[^a-z0-9\s]+")


def normalize_entity_name(name: str) -> str:
    """Produce canonical normalized key for entity lookup and deduplication."""
    stripped = name.strip().lower()
    # Collapse punctuated acronyms like "A.I." -> "ai", "U.S.A." -> "usa"
    if re.fullmatch(r"(?:[a-z]\.){2,}", stripped):
        return stripped.replace(".", "")
    cleaned = _PUNCT_STRIP_RE.sub(" ", stripped)
    return re.sub(r"\s+", " ", cleaned).strip()


def _initialism(phrase: str) -> str:
    words = [w for w in normalize_entity_name(phrase).split() if len(w) > 1]
    if len(words) < 2:
        return ""
    return "".join(w[0] for w in words)


def _token_jaccard(a: str, b: str) -> float:
    tokens_a = set(normalize_entity_name(a).split())
    tokens_b = set(normalize_entity_name(b).split())
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def _compute_similarity(
    name_a: str,
    vec_a: Optional[List[float]],
    name_b: str,
    vec_b: Optional[List[float]],
) -> float:
    norm_a = normalize_entity_name(name_a)
    norm_b = normalize_entity_name(name_b)
    seq_sim = SequenceMatcher(None, norm_a, norm_b).ratio()
    jaccard = _token_jaccard(norm_a, norm_b)
    embed_sim = cosine_similarity(vec_a, vec_b) if (vec_a and vec_b) else 0.0
    return max(seq_sim, 0.5 * jaccard + 0.5 * embed_sim, embed_sim * 0.95)


def resolve_or_create_entity(
    db: Session,
    user_id: str,
    name: str,
    entity_type: str,
    description: str = "",
    aliases: Iterable[str] = (),
) -> Tuple[Entity, bool]:
    """Resolve an entity conservatively; queue ambiguous matches for human review.

    Returns `(entity, created_new)`.
    """
    norm_name = normalize_entity_name(name)
    if not norm_name:
        norm_name = name.strip().lower()

    clean_aliases = []
    seen_alias_norms = {norm_name}
    for alias in aliases:
        a_clean = alias.strip()
        a_norm = normalize_entity_name(a_clean)
        if a_clean and a_norm and a_norm not in seen_alias_norms:
            clean_aliases.append(a_clean)
            seen_alias_norms.add(a_norm)

    existing_entities = list(
        db.scalars(select(Entity).where(Entity.user_id == user_id)).all()
    )

    # 1. Exact normalized name match
    for existing in existing_entities:
        if existing.normalized_name == norm_name:
            _merge_metadata_into_existing(existing, description, clean_aliases)
            db.add(existing)
            return existing, False

    # 2. Unambiguous alias or exact initialism match
    for existing in existing_entities:
        existing_alias_norms = {normalize_entity_name(a) for a in (existing.aliases or [])}
        # Match if incoming name is a known alias of existing entity
        if norm_name in existing_alias_norms:
            _merge_metadata_into_existing(existing, description, clean_aliases + [name])
            db.add(existing)
            return existing, False
        # Match if existing entity's name is in incoming entity's explicit aliases (e.g. "AI" -> "Artificial Intelligence (AI)")
        if existing.normalized_name in seen_alias_norms:
            _merge_metadata_into_existing(existing, description, clean_aliases)
            db.add(existing)
            return existing, False
        # Match if existing is multi-word and incoming is its exact acronym AND listed as alias or exact initialism of same concept
        if _initialism(existing.name) == norm_name and norm_name in existing_alias_norms:
            _merge_metadata_into_existing(existing, description, clean_aliases)
            db.add(existing)
            return existing, False

    # 3. Create new entity (do NOT auto-merge ambiguous similarities!)
    embedder = get_embedding_provider()
    embed_text = f"{name}. {description}".strip()
    vector = embedder.embed_query(embed_text)

    new_entity = Entity(
        user_id=user_id,
        name=name.strip(),
        normalized_name=norm_name,
        description=description.strip(),
        entity_type=entity_type,
        aliases=clean_aliases,
        embedding=vector,
    )
    db.add(new_entity)
    db.flush()

    # 4. Check for ambiguous duplicate candidates to queue for manual review
    for existing in existing_entities:
        score = _compute_similarity(new_entity.name, new_entity.embedding, existing.name, existing.embedding)
        is_acronym_hint = (
            _initialism(existing.name) == norm_name
            or _initialism(new_entity.name) == existing.normalized_name
        )
        if is_acronym_hint or score >= 0.72:
            final_score = max(score, 0.82 if is_acronym_hint else score)
            reason = (
                f"Potential acronym/abbreviation match between '{new_entity.name}' and '{existing.name}'."
                if is_acronym_hint
                else f"High lexical/semantic similarity ({final_score:.2f}) between '{new_entity.name}' and '{existing.name}'."
            )
            _enqueue_merge_candidate(
                db=db,
                user_id=user_id,
                source_entity_id=new_entity.id,
                target_entity_id=existing.id,
                similarity_score=min(0.99, float(final_score)),
                reason=reason,
            )

    return new_entity, True


def _merge_metadata_into_existing(
    existing: Entity, description: str, new_aliases: List[str]
) -> None:
    if description.strip() and len(description.strip()) > len(existing.description or ""):
        existing.description = description.strip()
    current = list(existing.aliases or [])
    current_norms = {normalize_entity_name(a) for a in current} | {existing.normalized_name}
    for alias in new_aliases:
        norm = normalize_entity_name(alias)
        if norm and norm not in current_norms:
            current.append(alias)
            current_norms.add(norm)
    existing.aliases = current


def _enqueue_merge_candidate(
    db: Session,
    user_id: str,
    source_entity_id: str,
    target_entity_id: str,
    similarity_score: float,
    reason: str,
) -> None:
    if source_entity_id == target_entity_id:
        return
    existing = db.scalar(
        select(EntityMergeCandidate).where(
            EntityMergeCandidate.user_id == user_id,
            EntityMergeCandidate.status == MergeCandidateStatus.PENDING.value,
            (
                (EntityMergeCandidate.source_entity_id == source_entity_id)
                & (EntityMergeCandidate.target_entity_id == target_entity_id)
            )
            | (
                (EntityMergeCandidate.source_entity_id == target_entity_id)
                & (EntityMergeCandidate.target_entity_id == source_entity_id)
            ),
        )
    )
    if existing is None:
        db.add(
            EntityMergeCandidate(
                user_id=user_id,
                source_entity_id=source_entity_id,
                target_entity_id=target_entity_id,
                similarity_score=similarity_score,
                reason=reason,
                status=MergeCandidateStatus.PENDING.value,
            )
        )


def merge_entities(
    db: Session,
    user_id: str,
    source_entity: Entity,
    target_entity: Entity,
) -> Entity:
    """Merge `source_entity` into `target_entity`, preserving links and edges."""
    if source_entity.id == target_entity.id:
        return target_entity

    # Preserve source name and aliases on target
    _merge_metadata_into_existing(
        target_entity,
        source_entity.description,
        [source_entity.name] + list(source_entity.aliases or []),
    )

    # Transfer EntityDocumentLink rows
    source_links = list(
        db.scalars(
            select(EntityDocumentLink).where(
                EntityDocumentLink.entity_id == source_entity.id
            )
        ).all()
    )
    for link in source_links:
        existing_target_link = db.scalar(
            select(EntityDocumentLink).where(
                EntityDocumentLink.entity_id == target_entity.id,
                EntityDocumentLink.document_id == link.document_id,
            )
        )
        if existing_target_link is not None:
            existing_target_link.mention_count += link.mention_count
            db.delete(link)
        else:
            link.entity_id = target_entity.id
            db.add(link)

    # Reassign outgoing and incoming relationships
    outgoing = list(
        db.scalars(
            select(Relationship).where(
                Relationship.user_id == user_id,
                Relationship.source_entity_id == source_entity.id,
            )
        ).all()
    )
    for rel in outgoing:
        if rel.target_entity_id == target_entity.id:
            db.delete(rel)
        else:
            rel.source_entity_id = target_entity.id
            db.add(rel)

    incoming = list(
        db.scalars(
            select(Relationship).where(
                Relationship.user_id == user_id,
                Relationship.target_entity_id == source_entity.id,
            )
        ).all()
    )
    for rel in incoming:
        if rel.source_entity_id == target_entity.id:
            db.delete(rel)
        else:
            rel.target_entity_id = target_entity.id
            db.add(rel)

    # Clean up any pending merge candidates involving source_entity
    candidates = list(
        db.scalars(
            select(EntityMergeCandidate).where(
                EntityMergeCandidate.user_id == user_id,
                (EntityMergeCandidate.source_entity_id == source_entity.id)
                | (EntityMergeCandidate.target_entity_id == source_entity.id),
            )
        ).all()
    )
    for cand in candidates:
        cand.status = MergeCandidateStatus.APPROVED.value
        db.add(cand)

    db.flush()
    db.delete(source_entity)
    db.add(target_entity)
    return target_entity
