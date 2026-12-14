from dataclasses import dataclass
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models.provider import EncryptedProviderCredential
from app.models.user import UserSettings
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.embeddings.gemini_embed import GeminiEmbeddingProvider
from app.providers.embeddings.local_hash_embed import (
    LocalDeterministicEmbeddingProvider,
)
from app.providers.embeddings.ollama_embed import OllamaEmbeddingProvider
from app.providers.embeddings.openai_embed import OpenAIEmbeddingProvider


@dataclass
class ResolvedEmbeddingProvider:
    provider: EmbeddingProvider
    model: str
    api_key: Optional[str]
    base_url: Optional[str]


class EmbeddingProviderFactory:
    """Registry and user-scoped resolver for embedding providers."""

    _registry: Dict[str, EmbeddingProvider] = {}

    @classmethod
    def register(cls, provider: EmbeddingProvider) -> None:
        cls._registry[provider.provider_name] = provider

    @classmethod
    def get_provider(cls, name: str) -> EmbeddingProvider:
        key = name.lower().strip()
        if key not in cls._registry:
            raise ValueError(f"Unsupported embedding provider: {name}")
        return cls._registry[key]

    @classmethod
    def list_providers(cls) -> List[EmbeddingProvider]:
        ordered = ["local", "openai", "gemini", "ollama"]
        return [cls._registry[n] for n in ordered if n in cls._registry]

    @classmethod
    def resolve_for_user(
        cls, db: Session, user_id: UUID
    ) -> ResolvedEmbeddingProvider:
        settings = db.scalar(
            select(UserSettings).where(UserSettings.user_id == user_id)
        )
        prefs = (settings.preferences or {}) if settings else {}
        provider_name = (
            settings.default_embedding_provider if settings else "local"
        )
        if provider_name not in cls._registry:
            provider_name = "local"

        provider = cls.get_provider(provider_name)
        model = (
            settings.default_embedding_model
            if settings and settings.default_embedding_model
            else provider.default_model
        )
        base_url = prefs.get("embedding_base_url") or provider.default_base_url

        api_key: Optional[str] = None
        if provider.requires_api_key:
            # Prefer dedicated embedding credential; fall back to LLM credential for same vendor
            cred = db.scalar(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "embedding",
                    EncryptedProviderCredential.provider_name == provider.provider_name,
                )
            )
            if not cred:
                cred = db.scalar(
                    select(EncryptedProviderCredential).where(
                        EncryptedProviderCredential.user_id == user_id,
                        EncryptedProviderCredential.provider_type == "llm",
                        EncryptedProviderCredential.provider_name == provider.provider_name,
                    )
                )
            if cred:
                api_key = decrypt_secret(cred.encrypted_api_key, cred.nonce)
            else:
                # Fall back safely to local deterministic embeddings if external key isn't saved yet
                local = cls.get_provider("local")
                return ResolvedEmbeddingProvider(
                    provider=local,
                    model=local.default_model,
                    api_key=None,
                    base_url=None,
                )

        return ResolvedEmbeddingProvider(
            provider=provider,
            model=model,
            api_key=api_key,
            base_url=base_url,
        )


EmbeddingProviderFactory.register(LocalDeterministicEmbeddingProvider())
EmbeddingProviderFactory.register(OpenAIEmbeddingProvider())
EmbeddingProviderFactory.register(GeminiEmbeddingProvider())
EmbeddingProviderFactory.register(OllamaEmbeddingProvider())
