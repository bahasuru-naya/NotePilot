from abc import ABC, abstractmethod
from typing import List, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel


class ModelCapabilities(BaseModel):
    """Explicit capability metadata per provider/model."""

    supports_tool_calling: bool = True
    supports_structured_output: bool = True
    supports_streaming: bool = True
    supports_vision: bool = False
    max_context_tokens: int = 8192


class ModelDescriptor(BaseModel):
    """Descriptor for an available model exposed by a provider."""

    id: str
    display_name: str
    capabilities: ModelCapabilities


class ConnectionTestResult(BaseModel):
    """Result of validating provider credentials/endpoint connectivity."""

    success: bool
    provider_name: str
    model: str
    message: str
    latency_ms: int = 0
    discovered_models: List[str] = []


class LLMProvider(ABC):
    """Abstract base interface for all NotePilot LLM providers."""

    provider_name: str
    display_name: str
    requires_api_key: bool = True
    supports_base_url: bool = False
    default_model: str
    default_base_url: Optional[str] = None

    @abstractmethod
    def list_models(self) -> List[ModelDescriptor]:
        """Return known models and their capabilities."""

    @abstractmethod
    def get_capabilities(self, model: str) -> ModelCapabilities:
        """Return capability flags for the specified model."""

    @abstractmethod
    def get_chat_model(
        self,
        model: str,
        temperature: float,
        max_tokens: int,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> BaseChatModel:
        """Instantiate a LangChain BaseChatModel configured for runtime execution."""

    @abstractmethod
    async def test_connection(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> ConnectionTestResult:
        """Verify credentials and connectivity against the provider API."""
