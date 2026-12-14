import json
import re
from typing import Any, Dict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from app.providers.base import ModelCapabilities


def strip_html(html_text: str) -> str:
    """Extract clean readable text from TipTap HTML."""
    text = re.sub(r"<(br|p|div|li|h[1-6])[^>]*>", "\n", html_text or "", flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Safely extract the first JSON object from an LLM response string."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.S)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, flags=re.S)
        if brace_match:
            cleaned = brace_match.group(1)
    return json.loads(cleaned)


async def invoke_structured_or_json(
    chat_model: BaseChatModel,
    capabilities: ModelCapabilities,
    schema_cls: type[BaseModel],
    system_prompt: str,
    user_prompt: str,
) -> BaseModel:
    """
    Use native structured output when the active model supports it;
    otherwise fall back safely to JSON prompt parsing + Pydantic validation.
    """
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]
    if capabilities.supports_structured_output and hasattr(
        chat_model, "with_structured_output"
    ):
        try:
            structured_llm = chat_model.with_structured_output(schema_cls)
            result = await structured_llm.ainvoke(messages)
            if isinstance(result, schema_cls):
                return result
            return schema_cls.model_validate(result)
        except Exception:
            # Safe fallback to validated JSON parsing if vendor wrapper rejects schema
            pass

    response = await chat_model.ainvoke(
        [
            SystemMessage(
                content=(
                    system_prompt
                    + "\nRespond ONLY with a single valid JSON object matching the requested fields."
                )
            ),
            HumanMessage(content=user_prompt),
        ]
    )
    content = response.content if isinstance(response.content, str) else str(response.content)
    parsed = extract_json_object(content)
    return schema_cls.model_validate(parsed)
