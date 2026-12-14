from dataclasses import dataclass
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models.provider import EncryptedProviderCredential, SearchProviderConfig
from app.tools.search.base import SearchProvider
from app.tools.search.brave_provider import BraveSearchProvider
from app.tools.search.serpapi_provider import SerpAPISearchProvider
from app.tools.search.tavily_provider import TavilySearchProvider


@dataclass
class ResolvedSearchProvider:
    provider: SearchProvider
    api_key: str
    max_results: int
    auto_search_enabled: bool
    search_trigger_mode: str


class SearchProviderFactory:
    """Registry and user-scoped resolver for Web Search providers."""

    _registry: Dict[str, SearchProvider] = {}

    @classmethod
    def register(cls, provider: SearchProvider) -> None:
        cls._registry[provider.provider_name] = provider

    @classmethod
    def get_provider(cls, provider_name: str) -> SearchProvider:
        key = provider_name.lower().strip()
        if key not in cls._registry:
            raise ValueError(f"Unsupported search provider: {provider_name}")
        return cls._registry[key]

    @classmethod
    def list_providers(cls) -> List[SearchProvider]:
        ordered = ["tavily", "brave", "serpapi"]
        return [cls._registry[n] for n in ordered if n in cls._registry]

    @classmethod
    def resolve_for_user(
        cls, db: Session, user_id: UUID
    ) -> Optional[ResolvedSearchProvider]:
        cfg = db.scalar(
            select(SearchProviderConfig).where(
                SearchProviderConfig.user_id == user_id,
                SearchProviderConfig.is_default.is_(True),
            )
        )
        if not cfg:
            cfg = db.scalar(
                select(SearchProviderConfig).where(
                    SearchProviderConfig.user_id == user_id
                )
            )
        if not cfg:
            return None

        cred = db.scalar(
            select(EncryptedProviderCredential).where(
                EncryptedProviderCredential.user_id == user_id,
                EncryptedProviderCredential.provider_type == "search",
                EncryptedProviderCredential.provider_name == cfg.provider_name,
            )
        )
        if not cred:
            return None

        provider = cls.get_provider(cfg.provider_name)
        api_key = decrypt_secret(cred.encrypted_api_key, cred.nonce)
        return ResolvedSearchProvider(
            provider=provider,
            api_key=api_key,
            max_results=cfg.max_results,
            auto_search_enabled=cfg.auto_search_enabled,
            search_trigger_mode=cfg.search_trigger_mode,
        )


SearchProviderFactory.register(TavilySearchProvider())
SearchProviderFactory.register(BraveSearchProvider())
SearchProviderFactory.register(SerpAPISearchProvider())
