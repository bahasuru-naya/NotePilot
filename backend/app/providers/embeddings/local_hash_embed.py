import hashlib
import re
from typing import List, Optional

from app.providers.embeddings.base import (
    TARGET_VECTOR_DIM,
    EmbeddingModelDescriptor,
    EmbeddingProvider,
    normalize_vector,
)


class LocalDeterministicEmbeddingProvider(EmbeddingProvider):
    """
    Zero-dependency local feature-hashing embedding provider.
    Produces deterministic 1536-dim L2-normalized vectors using token + char n-gram
    projections so semantic indexing works offline without external API keys.
    """

    provider_name = "local"
    display_name = "Local Built-in Embeddings"
    requires_api_key = False
    supports_base_url = False
    default_model = "notepilot-local-hash-v1"

    def list_models(self) -> List[EmbeddingModelDescriptor]:
        return [
            EmbeddingModelDescriptor(
                id="notepilot-local-hash-v1",
                display_name="NotePilot Local Hash (1536d)",
                native_dimensions=TARGET_VECTOR_DIM,
            )
        ]

    async def embed_texts(
        self,
        texts: List[str],
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> List[List[float]]:
        results: List[List[float]] = []
        for text in texts:
            vec = [0.0] * TARGET_VECTOR_DIM
            tokens = re.findall(r"[a-z0-9]{2,}", text.lower())
            features = list(tokens)
            for tok in tokens:
                if len(tok) >= 4:
                    features.extend(tok[i : i + 3] for i in range(len(tok) - 2))

            for feat in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                bucket = int.from_bytes(digest[:4], "little") % TARGET_VECTOR_DIM
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                weight = 1.5 if len(feat) > 3 else 0.75
                vec[bucket] += sign * weight

            results.append(normalize_vector(vec, TARGET_VECTOR_DIM))
        return results
