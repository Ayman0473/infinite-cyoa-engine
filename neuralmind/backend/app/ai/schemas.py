"""Strict Pydantic schemas for structured AI knowledge extraction."""

from typing import List, Literal

from pydantic import BaseModel, Field, field_validator

from app.models.knowledge import EntityType, ExtractionMethod

ALLOWED_ENTITY_TYPES = {item.value for item in EntityType}

ALLOWED_RELATIONSHIP_TYPES = {
    "IS_A",
    "PART_OF",
    "RELATED_TO",
    "USES",
    "DEVELOPED_BY",
    "CAUSES",
    "DEPENDS_ON",
    "LOCATED_IN",
    "CONTRASTS_WITH",
    "DERIVED_FROM",
}


class ExtractedEntity(BaseModel):
    """Structured entity returned by an LLM or local extractor."""

    name: str = Field(min_length=1, max_length=200)
    entity_type: str = Field(default=EntityType.CONCEPT.value)
    description: str = Field(default="", max_length=1000)
    aliases: List[str] = Field(default_factory=list)

    @field_validator("entity_type")
    @classmethod
    def _validate_entity_type(cls, value: str) -> str:
        if value in ALLOWED_ENTITY_TYPES:
            return value
        lowered = value.strip().lower()
        for allowed in ALLOWED_ENTITY_TYPES:
            if allowed.lower() == lowered:
                return allowed
        return EntityType.CONCEPT.value


class ExtractedRelationship(BaseModel):
    """Structured relationship returned by an LLM or local extractor."""

    source_name: str = Field(min_length=1, max_length=200)
    target_name: str = Field(min_length=1, max_length=200)
    relationship_type: str = Field(default="RELATED_TO")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    supporting_text: str = Field(default="", max_length=1000)
    extraction_method: Literal["explicit", "inferred"] = ExtractionMethod.EXPLICIT.value

    @field_validator("relationship_type")
    @classmethod
    def _validate_rel_type(cls, value: str) -> str:
        normalized = value.strip().upper().replace(" ", "_")
        if normalized in ALLOWED_RELATIONSHIP_TYPES:
            return normalized
        return "RELATED_TO"


class ExtractionResult(BaseModel):
    """Complete structured extraction output for a document."""

    entities: List[ExtractedEntity] = Field(default_factory=list)
    relationships: List[ExtractedRelationship] = Field(default_factory=list)
    provider: str = "local_heuristic"
