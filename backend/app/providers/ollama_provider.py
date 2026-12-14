import time
from typing import List, Optional
from urllib.parse import urlparse

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_ollama import ChatOllama

from app.providers.base import (
    ConnectionTestResult,
    LLMProvider,
    ModelCapabilities,
    ModelDescriptor,
)

OLLAMA_MODELS: List[ModelDescriptor] = [
    ModelDescriptor(
        id="llama3.2",
        display_name="Llama 3.2 (Local)",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=131072,
        ),
    ),
    ModelDescriptor(
        id="qwen2.5:7b",
        display_name="Qwen 2.5 7B (Local)",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=32768,
        ),
    ),
    ModelDescriptor(
        id="mistral",
        display_name="Mistral 7B (Local)",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=False,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=32768,
        ),
    ),
    ModelDescriptor(
        id="deepseek-r1:8b",
        display_name="DeepSeek R1 8B (Local)",
        capabilities=ModelCapabilities(
            supports_tool_calling=False,
            supports_structured_output=False,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=32768,
        ),
    ),
]


def normalize_ollama_url(base_url: Optional[str]) -> str:
    url = (base_url or "http://localhost:11434").strip().rstrip("/")
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Ollama base URL must be a valid http:// or https:// URL.")
    return url


class OllamaProvider(LLMProvider):
    """Local Ollama model server provider."""

    provider_name = "ollama"
    display_name = "Ollama (Local)"
    requires_api_key = False
    supports_base_url = True
    default_model = "llama3.2"
    default_base_url = "http://localhost:11434"

    def list_models(self) -> List[ModelDescriptor]:
        return OLLAMA_MODELS

    def get_capabilities(self, model: str) -> ModelCapabilities:
        for item in OLLAMA_MODELS:
            if item.id == model:
                return item.capabilities
        # Conservative capability profile for arbitrary custom local models.
        return ModelCapabilities(
            supports_tool_calling=False,
            supports_structured_output=False,
            supports_streaming=True,
            supports_vision=False,
            max_context_tokens=8192,
        )

    def get_chat_model(
        self,
        model: str,
        temperature: float,
        max_tokens: int,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> BaseChatModel:
        resolved_url = normalize_ollama_url(base_url)
        return ChatOllama(
            model=model or self.default_model,
            base_url=resolved_url,
            temperature=temperature,
            num_predict=max_tokens,
        )

    async def test_connection(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> ConnectionTestResult:
        try:
            resolved_url = normalize_ollama_url(base_url)
        except ValueError as exc:
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message=str(exc),
            )

        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(f"{resolved_url}/api/tags")
            latency_ms = int((time.perf_counter() - started) * 1000)
            if resp.status_code == 200:
                data = resp.json()
                discovered = [m["name"] for m in data.get("models", []) if "name" in m]
                return ConnectionTestResult(
                    success=True,
                    provider_name=self.provider_name,
                    model=model,
                    message=f"Connected to Ollama at {resolved_url}.",
                    latency_ms=latency_ms,
                    discovered_models=discovered,
                )
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message=f"Ollama returned HTTP {resp.status_code}.",
                latency_ms=latency_ms,
            )
        except httpx.HTTPError:
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message=f"Unable to reach Ollama server at {resolved_url}.",
            )
