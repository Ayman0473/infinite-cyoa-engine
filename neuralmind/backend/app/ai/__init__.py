"""AI extraction and provider exports."""

from app.ai.local_extractor import extract_locally
from app.ai.provider import (
    LLMProvider,
    LocalDevelopmentLLMProvider,
    OllamaLLMProvider,
    OpenAICompatibleLLMProvider,
    get_llm_provider,
)
from app.ai.schemas import ExtractedEntity, ExtractedRelationship, ExtractionResult

__all__ = [
    "ExtractedEntity",
    "ExtractedRelationship",
    "ExtractionResult",
    "LLMProvider",
    "LocalDevelopmentLLMProvider",
    "OllamaLLMProvider",
    "OpenAICompatibleLLMProvider",
    "extract_locally",
    "get_llm_provider",
]
