"""Entity extraction, relationship extraction, and normalization tests."""

from sqlalchemy.orm import Session

from app.ai.local_extractor import extract_locally
from app.ai.schemas import ExtractedEntity, ExtractedRelationship
from app.models.knowledge import EntityMergeCandidate, MergeCandidateStatus
from app.models.user import User
from app.core.security import hash_password
from app.services.entity_normalization import (
    normalize_entity_name,
    resolve_or_create_entity,
)


def test_local_extractor_identifies_entities_explicit_and_inferred_links() -> None:
    text = (
        "Artificial Intelligence (AI) encompasses Machine Learning. "
        "Deep Learning is a subset of Machine Learning. "
        "Computer Vision uses Deep Learning for Image Recognition.\n"
        "PyTorch enables rapid Neural Networks prototyping."
    )
    result = extract_locally(text, document_title="AI Overview")
    names = {e.name.lower() for e in result.entities}

    assert "artificial intelligence" in names
    assert "deep learning" in names
    assert "machine learning" in names
    assert "computer vision" in names

    ai_entity = next(e for e in result.entities if e.name.lower() == "artificial intelligence")
    assert "AI" in ai_entity.aliases

    explicit_edges = [r for r in result.relationships if r.extraction_method == "explicit"]
    assert any(
        r.source_name.lower() == "deep learning"
        and r.target_name.lower() == "machine learning"
        and r.relationship_type == "IS_A"
        for r in explicit_edges
    )
    assert any(
        r.source_name.lower() == "computer vision"
        and r.target_name.lower() == "deep learning"
        and r.relationship_type == "USES"
        for r in explicit_edges
    )

    # Adjacent sentences without direct co-occurrence produce inferred links
    inferred_edges = [r for r in result.relationships if r.extraction_method == "inferred"]
    assert len(inferred_edges) >= 1
    assert all(r.confidence < 0.7 for r in inferred_edges)


def test_pydantic_extraction_schemas_normalize_unknown_types() -> None:
    ent = ExtractedEntity(name="Graph RAG", entity_type="UnknownCategory")
    assert ent.entity_type == "Concept"

    rel = ExtractedRelationship(
        source_name="A",
        target_name="B",
        relationship_type="invalid_rel",
        confidence=0.9,
    )
    assert rel.relationship_type == "RELATED_TO"


def test_entity_normalization_and_ambiguous_merge_queue(db_session: Session) -> None:
    user = User(email="norm@example.com", hashed_password=hash_password("Password123!"))
    db_session.add(user)
    db_session.commit()

    # Exact alias resolution: "Artificial Intelligence" with alias "AI", then "A.I."
    ai_ent, created_1 = resolve_or_create_entity(
        db_session,
        user.id,
        name="Artificial Intelligence",
        entity_type="Concept",
        aliases=["AI"],
    )
    assert created_1 is True
    assert normalize_entity_name("A.I.") == "ai"

    resolved_ai, created_2 = resolve_or_create_entity(
        db_session,
        user.id,
        name="A.I.",
        entity_type="Concept",
    )
    assert created_2 is False
    assert resolved_ai.id == ai_ent.id

    # Ambiguous similarity: "Neural Network" vs "Neural Networks" must NOT auto-merge
    nn_singular, created_3 = resolve_or_create_entity(
        db_session,
        user.id,
        name="Neural Network",
        entity_type="Concept",
    )
    nn_plural, created_4 = resolve_or_create_entity(
        db_session,
        user.id,
        name="Neural Networks",
        entity_type="Concept",
    )
    db_session.commit()

    assert created_3 is True
    assert created_4 is True
    assert nn_singular.id != nn_plural.id

    candidates = db_session.query(EntityMergeCandidate).filter_by(
        user_id=user.id, status=MergeCandidateStatus.PENDING.value
    ).all()
    assert len(candidates) >= 1
