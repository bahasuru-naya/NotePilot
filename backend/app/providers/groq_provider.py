import time
from typing import List, Optional

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq

from app.providers.base import (
    ConnectionTestResult,
    LLMProvider,
    ModelCapabilities,
    ModelDescriptor,
)

GROQ_MODELS: List[ModelDescriptor] = [
    ModelDescriptor(
        id="openai/gpt-oss-120b",
        display_name="OpenAI GPT-OSS 120B",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=131072,
        ),
    ),
    ModelDescriptor(
        id="openai/gpt-oss-20b",
        display_name="OpenAI GPT-OSS 20B",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=131072,
        ),
    ),
    ModelDescriptor(
        id="qwen/qwen3.8-27b",
        display_name="Qwen 3.8 27B",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=131072,
        ),
    ),
    ModelDescriptor(
        id="llama-3.3-70b-versatile",
        display_name="Llama 3.3 70B Versatile",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=131072,
        ),
    ),
    ModelDescriptor(
        id="llama-3.1-8b-instant",
        display_name="Llama 3.1 8B Instant",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=131072,
        ),
    ),
    ModelDescriptor(
        id="openai/gpt-oss-safeguard-20b",
        display_name="OpenAI GPT-OSS Safeguard 20B",
        capabilities=ModelCapabilities(
            supports_tool_calling=False,
            supports_structured_output=False,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=131072,
        ),
    ),
]


class GroqProvider(LLMProvider):
    """Default NotePilot LLM provider backed by Groq Cloud."""

    provider_name = "groq"
    display_name = "Groq"
    requires_api_key = True
    supports_base_url = False
    default_model = "openai/gpt-oss-120b"

    def list_models(self) -> List[ModelDescriptor]:
        return GROQ_MODELS

    def get_capabilities(self, model: str) -> ModelCapabilities:
        for item in GROQ_MODELS:
            if item.id == model:
                return item.capabilities
        return ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=False,
            supports_streaming=True,
            max_context_tokens=32768,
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
            raise ValueError("Groq API key is required.")
        return ChatGroq(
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
                message="API key is not configured for Groq.",
            )

        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                )
            latency_ms = int((time.perf_counter() - started) * 1000)
            if resp.status_code == 200:
                data = resp.json()
                discovered = sorted(
                    m["id"]
                    for m in data.get("data", [])
                    if "id" in m
                    and not any(
                        skip in m["id"].lower()
                        for skip in ("whisper", "orpheus", "prompt-guard")
                    )
                )
                return ConnectionTestResult(
                    success=True,
                    provider_name=self.provider_name,
                    model=model,
                    message="Connected to Groq API successfully.",
                    latency_ms=latency_ms,
                    discovered_models=discovered[:40],
                )
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message=f"Groq authentication failed (HTTP {resp.status_code}).",
                latency_ms=latency_ms,
            )
        except httpx.HTTPError:
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message="Unable to reach Groq API endpoint.",
            )
