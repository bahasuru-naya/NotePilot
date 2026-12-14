import time
from typing import List, Optional

import httpx
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel

from app.providers.base import (
    ConnectionTestResult,
    LLMProvider,
    ModelCapabilities,
    ModelDescriptor,
)

ANTHROPIC_MODELS: List[ModelDescriptor] = [
    ModelDescriptor(
        id="claude-3-5-sonnet-latest",
        display_name="Claude 3.5 Sonnet",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=200000,
        ),
    ),
    ModelDescriptor(
        id="claude-3-7-sonnet-latest",
        display_name="Claude 3.7 Sonnet",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=200000,
        ),
    ),
    ModelDescriptor(
        id="claude-3-5-haiku-latest",
        display_name="Claude 3.5 Haiku",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=200000,
        ),
    ),
]


class AnthropicProvider(LLMProvider):
    """Anthropic Claude provider integration."""

    provider_name = "anthropic"
    display_name = "Anthropic Claude"
    requires_api_key = True
    supports_base_url = False
    default_model = "claude-3-5-sonnet-latest"

    def list_models(self) -> List[ModelDescriptor]:
        return ANTHROPIC_MODELS

    def get_capabilities(self, model: str) -> ModelCapabilities:
        for item in ANTHROPIC_MODELS:
            if item.id == model:
                return item.capabilities
        return ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            max_context_tokens=200000,
        )

    def get_chat_model(
        self,
        model: str,
        temperature: float,
        max_tokens: int,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> BaseChatModel:
        if not api_key:
            raise ValueError("Anthropic API key is required.")
        return ChatAnthropic(
            model=model or self.default_model,
            api_key=api_key,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    async def test_connection(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> ConnectionTestResult:
        if not api_key:
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message="API key is not configured for Anthropic Claude.",
            )

        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "https://api.anthropic.com/v1/models",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                    },
                )
            latency_ms = int((time.perf_counter() - started) * 1000)
            if resp.status_code == 200:
                data = resp.json()
                discovered = [m["id"] for m in data.get("data", []) if "id" in m]
                return ConnectionTestResult(
                    success=True,
                    provider_name=self.provider_name,
                    model=model,
                    message="Connected to Anthropic API successfully.",
                    latency_ms=latency_ms,
                    discovered_models=discovered[:30],
                )
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message=f"Anthropic authentication failed (HTTP {resp.status_code}).",
                latency_ms=latency_ms,
            )
        except httpx.HTTPError:
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message="Unable to reach Anthropic API endpoint.",
            )
