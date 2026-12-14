"""Embedding provider abstraction supporting SentenceTransformers and local fallback."""

import hashlib
import math
import re
from abc import ABC, abstractmethod
from typing import List, Sequence

from app.core.config import get_settings


class EmbeddingProvider(ABC):
    """Abstract interface for dense text embedding generation."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Return vector dimensionality."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable identifier of the active embedding backend."""

    @abstractmethod
    def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        """Generate normalized embedding vectors for a batch of texts."""

    def embed_query(self, text: str) -> List[float]:
        """Generate an embedding vector for a single search query."""
        return self.embed_texts([text])[0]


class LocalHashingEmbeddingProvider(EmbeddingProvider):
    """Deterministic local development embedding using signed token + bigram hashing.

    Produces L2-normalized vectors in `dimension` space without requiring PyTorch
    or external API keys, clearly tagged as local lexical-semantic embeddings.
    """

    def __init__(self, dimension: int = 384) -> None:
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def provider_name(self) -> str:
        return "local_hashing"

    def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> List[float]:
        vec = [0.0] * self._dimension
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            return vec

        features: list[tuple[str, float]] = [(tok, 1.0) for tok in tokens]
        # Add character trigrams and word bigrams for morphological/phrase similarity
        for i in range(len(tokens) - 1):
            features.append((f"{tokens[i]}_{tokens[i + 1]}", 1.25))
        for tok in tokens:
            if len(tok) >= 4:
                for i in range(len(tok) - 2):
                    features.append((f"c3:{tok[i:i+3]}", 0.4))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            raw_int = int.from_bytes(digest, "little")
            idx = raw_int % self._dimension
            sign = 1.0 if ((raw_int >> 1) & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec


class SentenceTransformerEmbeddingProvider(EmbeddingProvider):
    """Open-source neural embedding provider powered by sentence-transformers."""

    def __init__(self, model_name: str, dimension: int = 384) -> None:
        from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]

        self._model_name = model_name
        self._model = SentenceTransformer(model_name)
        inferred_dim = self._model.get_sentence_embedding_dimension()
        self._dimension = int(inferred_dim) if inferred_dim else dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def provider_name(self) -> str:
        return f"sentence_transformers:{self._model_name}"

    def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        if not texts:
            return []
        vectors = self._model.encode(list(texts), normalize_embeddings=True)
        return [[float(x) for x in row] for row in vectors]


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


_provider: EmbeddingProvider | None = None


def get_embedding_provider() -> EmbeddingProvider:
    """Return configured embedding provider (with safe fallback if model library absent)."""
    global _provider
    if _provider is not None:
        return _provider

    settings = get_settings()
    if settings.embedding_provider == "sentence_transformers":
        try:
            _provider = SentenceTransformerEmbeddingProvider(
                model_name=settings.embedding_model,
                dimension=settings.embedding_dimension,
            )
            return _provider
        except ImportError:
            pass

    _provider = LocalHashingEmbeddingProvider(dimension=settings.embedding_dimension)
    return _provider


def reset_embedding_provider() -> None:
    """Reset cached provider (helpful in tests when settings change)."""
    global _provider
    _provider = None
