from typing import List, Optional

import httpx

from app.providers.embeddings.base import (
    TARGET_VECTOR_DIM,
    EmbeddingModelDescriptor,
    EmbeddingProvider,
    normalize_vector,
)


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """OpenAI text-embedding-3 provider."""

    provider_name = "openai"
    display_name = "OpenAI Embeddings"
    requires_api_key = True
    supports_base_url = False
    default_model = "text-embedding-3-small"

    def list_models(self) -> List[EmbeddingModelDescriptor]:
        return [
            EmbeddingModelDescriptor(
                id="text-embedding-3-small",
                display_name="text-embedding-3-small (1536d)",
                native_dimensions=1536,
            ),
            EmbeddingModelDescriptor(
                id="text-embedding-3-large",
                display_name="text-embedding-3-large (1536d truncated)",
                native_dimensions=1536,
            ),
        ]

    async def embed_texts(
        self,
        texts: List[str],
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> List[List[float]]:
        if not api_key:
            raise ValueError("OpenAI API key is required for OpenAI embeddings.")
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model or self.default_model,
                    "input": texts,
                    "dimensions": TARGET_VECTOR_DIM,
                },
            )
            resp.raise_for_status()
            data = resp.json()
        return [
            normalize_vector(item["embedding"], TARGET_VECTOR_DIM)
            for item in data.get("data", [])
        ]
