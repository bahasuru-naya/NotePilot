import time
from typing import List, Optional

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.providers.base import (
    ConnectionTestResult,
    LLMProvider,
    ModelCapabilities,
    ModelDescriptor,
)

OPENAI_MODELS: List[ModelDescriptor] = [
    ModelDescriptor(
        id="gpt-4o-mini",
        display_name="GPT-4o Mini",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=128000,
        ),
    ),
    ModelDescriptor(
        id="gpt-4o",
        display_name="GPT-4o",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=128000,
        ),
    ),
    ModelDescriptor(
        id="gpt-4.1-mini",
        display_name="GPT-4.1 Mini",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=1047576,
        ),
    ),
    ModelDescriptor(
        id="o3-mini",
        display_name="o3 Mini",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=200000,
        ),
    ),
]


class OpenAIProvider(LLMProvider):
    """OpenAI / ChatGPT provider integration."""

    provider_name = "openai"
    display_name = "OpenAI / ChatGPT"
    requires_api_key = True
    supports_base_url = False
    default_model = "gpt-4o-mini"

    def list_models(self) -> List[ModelDescriptor]:
        return OPENAI_MODELS

    def get_capabilities(self, model: str) -> ModelCapabilities:
        for item in OPENAI_MODELS:
            if item.id == model:
                return item.capabilities
        return ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            max_context_tokens=128000,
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
            raise ValueError("OpenAI API key is required.")
        return ChatOpenAI(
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
                message="API key is not configured for OpenAI.",
            )

        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "https://api.openai.com/v1/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                )
            latency_ms = int((time.perf_counter() - started) * 1000)
            if resp.status_code == 200:
                data = resp.json()
                discovered = sorted(
                    m["id"]
                    for m in data.get("data", [])
                    if "id" in m and ("gpt" in m["id"] or m["id"].startswith("o"))
                )
                return ConnectionTestResult(
                    success=True,
                    provider_name=self.provider_name,
                    model=model,
                    message="Connected to OpenAI API successfully.",
                    latency_ms=latency_ms,
                    discovered_models=discovered[:40],
                )
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message=f"OpenAI authentication failed (HTTP {resp.status_code}).",
                latency_ms=latency_ms,
            )
        except httpx.HTTPError:
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message="Unable to reach OpenAI API endpoint.",
            )
