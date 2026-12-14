from dataclasses import dataclass
from typing import Dict, List, Optional
from uuid import UUID

from langchain_core.language_models.chat_models import BaseChatModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret
from app.models.provider import EncryptedProviderCredential, LLMProviderConfig
from app.providers.anthropic_provider import AnthropicProvider
from app.providers.base import LLMProvider, ModelCapabilities
from app.providers.gemini_provider import GeminiProvider
from app.providers.groq_provider import GroqProvider
from app.providers.ollama_provider import OllamaProvider
from app.providers.openai_provider import OpenAIProvider


@dataclass
class ResolvedLLM:
    """Runtime-resolved LLM client and metadata for LangGraph nodes."""

    provider_name: str
    model: str
    chat_model: BaseChatModel
    capabilities: ModelCapabilities


class LLMFactory:
    """Registry and dynamic runtime resolver for all supported LLM providers."""

    _registry: Dict[str, LLMProvider] = {}

    @classmethod
    def register(cls, provider: LLMProvider) -> None:
        cls._registry[provider.provider_name] = provider

    @classmethod
    def get_provider(cls, provider_name: str) -> LLMProvider:
        key = provider_name.lower().strip()
        if key not in cls._registry:
            raise ValueError(f"Unsupported LLM provider: {provider_name}")
        return cls._registry[key]

    @classmethod
    def list_providers(cls) -> List[LLMProvider]:
        ordered = ["groq", "openai", "anthropic", "gemini", "ollama"]
        result = [cls._registry[name] for name in ordered if name in cls._registry]
        for name, provider in cls._registry.items():
            if name not in ordered:
                result.append(provider)
        return result

    @classmethod
    def resolve_for_user(
        cls,
        db: Session,
        user_id: UUID,
        provider_override: Optional[str] = None,
    ) -> ResolvedLLM:
        """
        Dynamically resolve the user's active (or overridden) LLM provider
        using encrypted credentials stored in PostgreSQL.
        """
        if provider_override:
            cfg = db.scalar(
                select(LLMProviderConfig).where(
                    LLMProviderConfig.user_id == user_id,
                    LLMProviderConfig.provider_name == provider_override.lower().strip(),
                )
            )
        else:
            cfg = db.scalar(
                select(LLMProviderConfig).where(
                    LLMProviderConfig.user_id == user_id,
                    LLMProviderConfig.is_default.is_(True),
                )
            )

        provider_name = cfg.provider_name if cfg else (provider_override or "groq")
        provider = cls.get_provider(provider_name)
        model = cfg.selected_model if cfg else provider.default_model
        temperature = cfg.temperature if cfg else 0.3
        max_tokens = cfg.max_tokens if cfg else 2048
        base_url = cfg.base_url if cfg else provider.default_base_url

        api_key: Optional[str] = None
        if provider.requires_api_key:
            cred = db.scalar(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "llm",
                    EncryptedProviderCredential.provider_name == provider_name,
                )
            )
            if not cred:
                raise ValueError(
                    f"No API key configured for '{provider.display_name}'. "
                    "Please add your API key in Settings -> AI Providers."
                )
            api_key = decrypt_secret(cred.encrypted_api_key, cred.nonce)

        chat_model = provider.get_chat_model(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=api_key,
            base_url=base_url,
        )
        capabilities = provider.get_capabilities(model)
        return ResolvedLLM(
            provider_name=provider_name,
            model=model,
            chat_model=chat_model,
            capabilities=capabilities,
        )


# Register built-in providers (Groq is default on new installations).
LLMFactory.register(GroqProvider())
LLMFactory.register(OpenAIProvider())
LLMFactory.register(AnthropicProvider())
LLMFactory.register(GeminiProvider())
LLMFactory.register(OllamaProvider())
