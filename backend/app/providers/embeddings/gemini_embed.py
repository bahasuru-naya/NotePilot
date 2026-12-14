from typing import List, Optional

import httpx

from app.providers.embeddings.base import (
    TARGET_VECTOR_DIM,
    EmbeddingModelDescriptor,
    EmbeddingProvider,
    normalize_vector,
)


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Google Gemini text-embedding provider."""

    provider_name = "gemini"
    display_name = "Google Gemini Embeddings"
    requires_api_key = True
    supports_base_url = False
    default_model = "text-embedding-004"

    def list_models(self) -> List[EmbeddingModelDescriptor]:
        return [
            EmbeddingModelDescriptor(
                id="text-embedding-004",
                display_name="text-embedding-004 (768d -> 1536d)",
                native_dimensions=768,
            )
        ]

    async def embed_texts(
        self,
        texts: List[str],
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> List[List[float]]:
        if not api_key:
            raise ValueError("Google Gemini API key is required for Gemini embeddings.")
        model_id = model or self.default_model
        vectors: List[List[float]] = []
        async with httpx.AsyncClient(timeout=20.0) as client:
            for text in texts:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:embedContent",
                    headers={"x-goog-api-key": api_key},
                    json={"content": {"parts": [{"text": text}]}},
                )
                resp.raise_for_status()
                vals = resp.json().get("embedding", {}).get("values", [])
                vectors.append(normalize_vector(vals, TARGET_VECTOR_DIM))
        return vectors
