import math
from abc import ABC, abstractmethod
from typing import List, Optional

from pydantic import BaseModel

TARGET_VECTOR_DIM = 1536


def normalize_vector(vec: List[float], target_dim: int = TARGET_VECTOR_DIM) -> List[float]:
    """Pad or truncate vector to target_dim and L2-normalize."""
    if len(vec) < target_dim:
        adjusted = list(vec) + [0.0] * (target_dim - len(vec))
    else:
        adjusted = list(vec[:target_dim])
    norm = math.sqrt(sum(x * x for x in adjusted))
    if norm > 0:
        return [x / norm for x in adjusted]
    return adjusted


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class EmbeddingModelDescriptor(BaseModel):
    id: str
    display_name: str
    native_dimensions: int


class EmbeddingProvider(ABC):
    """Abstract interface for NotePilot embedding providers."""

    provider_name: str
    display_name: str
    requires_api_key: bool = True
    supports_base_url: bool = False
    default_model: str
    default_base_url: Optional[str] = None

    @abstractmethod
    def list_models(self) -> List[EmbeddingModelDescriptor]:
        """Return available embedding models for this provider."""

    @abstractmethod
    async def embed_texts(
        self,
        texts: List[str],
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> List[List[float]]:
        """Generate normalized TARGET_VECTOR_DIM embeddings for texts."""

    async def embed_query(
        self,
        text: str,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> List[float]:
        vectors = await self.embed_texts(
            [text], model=model, api_key=api_key, base_url=base_url
        )
        return vectors[0] if vectors else [0.0] * TARGET_VECTOR_DIM
