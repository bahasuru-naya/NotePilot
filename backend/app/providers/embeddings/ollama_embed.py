from typing import List, Optional

import httpx

from app.providers.embeddings.base import (
    TARGET_VECTOR_DIM,
    EmbeddingModelDescriptor,
    EmbeddingProvider,
    normalize_vector,
)
from app.providers.ollama_provider import normalize_ollama_url


class OllamaEmbeddingProvider(EmbeddingProvider):
    """Local Ollama embedding provider."""

    provider_name = "ollama"
    display_name = "Ollama Local Embeddings"
    requires_api_key = False
    supports_base_url = True
    default_model = "nomic-embed-text"
    default_base_url = "http://localhost:11434"

    def list_models(self) -> List[EmbeddingModelDescriptor]:
        return [
            EmbeddingModelDescriptor(
                id="nomic-embed-text",
                display_name="nomic-embed-text (768d -> 1536d)",
                native_dimensions=768,
            ),
            EmbeddingModelDescriptor(
                id="mxbai-embed-large",
                display_name="mxbai-embed-large (1024d -> 1536d)",
                native_dimensions=1024,
            ),
        ]

    async def embed_texts(
        self,
        texts: List[str],
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> List[List[float]]:
        resolved_url = normalize_ollama_url(base_url)
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{resolved_url}/api/embed",
                json={"model": model or self.default_model, "input": texts},
            )
            resp.raise_for_status()
            data = resp.json()
        embeddings = data.get("embeddings", [])
        return [normalize_vector(v, TARGET_VECTOR_DIM) for v in embeddings]
