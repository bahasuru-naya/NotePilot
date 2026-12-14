import time
from typing import List, Optional

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI

from app.providers.base import (
    ConnectionTestResult,
    LLMProvider,
    ModelCapabilities,
    ModelDescriptor,
)

GEMINI_MODELS: List[ModelDescriptor] = [
    ModelDescriptor(
        id="gemini-2.5-flash",
        display_name="Gemini 2.5 Flash",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=1048576,
        ),
    ),
    ModelDescriptor(
        id="gemini-2.5-pro",
        display_name="Gemini 2.5 Pro",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=1048576,
        ),
    ),
    ModelDescriptor(
        id="gemini-2.0-flash",
        display_name="Gemini 2.0 Flash",
        capabilities=ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            supports_vision=True,
            max_context_tokens=1048576,
        ),
    ),
]


class GeminiProvider(LLMProvider):
    """Google Gemini provider integration."""

    provider_name = "gemini"
    display_name = "Google Gemini"
    requires_api_key = True
    supports_base_url = False
    default_model = "gemini-2.5-flash"

    def list_models(self) -> List[ModelDescriptor]:
        return GEMINI_MODELS

    def get_capabilities(self, model: str) -> ModelCapabilities:
        for item in GEMINI_MODELS:
            if item.id == model:
                return item.capabilities
        return ModelCapabilities(
            supports_tool_calling=True,
            supports_structured_output=True,
            supports_streaming=True,
            max_context_tokens=1048576,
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
            raise ValueError("Google Gemini API key is required.")
        return ChatGoogleGenerativeAI(
            model=model or self.default_model,
            google_api_key=api_key,
            temperature=temperature,
            max_output_tokens=max_tokens,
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
                message="API key is not configured for Google Gemini.",
            )

        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    headers={"x-goog-api-key": api_key},
                )
            latency_ms = int((time.perf_counter() - started) * 1000)
            if resp.status_code == 200:
                data = resp.json()
                discovered = [
                    m["name"].replace("models/", "")
                    for m in data.get("models", [])
                    if "name" in m and "gemini" in m["name"]
                ]
                return ConnectionTestResult(
                    success=True,
                    provider_name=self.provider_name,
                    model=model,
                    message="Connected to Google Gemini API successfully.",
                    latency_ms=latency_ms,
                    discovered_models=discovered[:30],
                )
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message=f"Gemini authentication failed (HTTP {resp.status_code}).",
                latency_ms=latency_ms,
            )
        except httpx.HTTPError:
            return ConnectionTestResult(
                success=False,
                provider_name=self.provider_name,
                model=model,
                message="Unable to reach Google Gemini API endpoint.",
            )
