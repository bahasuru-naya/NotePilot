import json
from typing import Any, List, Optional
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.providers.base import ModelCapabilities
from app.providers.factory import ResolvedLLM
from app.tools.search.base import SearchConnectionResult, SearchResult
from app.tools.search.webpage_fetcher import (
    is_safe_public_url,
    sanitize_webpage_html,
    wrap_untrusted_web_content,
)


class FakeSearchAwareChatModel(BaseChatModel):
    note_type: str = "research"

    @property
    def _llm_type(self) -> str:
        return "fake-search-aware"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        sys_text = str(messages[0].content)
        if "Note Classification Agent" in sys_text:
            payload = {"note_type": self.note_type, "detected_topics": ["rag", "pgvector"]}
        elif "Note Enhancement Engine" in sys_text:
            payload = {
                "enhanced_content": "<p>Retrieval-Augmented Generation combines retrieval and generation.</p>",
                "summary_short": "RAG overview.",
                "summary_detailed": "RAG combines pgvector retrieval with LLMs.",
                "key_takeaways": ["Hybrid search improves recall."],
            }
        elif "Web Research Analyst" in sys_text:
            # Intentionally include one real URL and one fabricated URL to verify non-fabrication guardrail
            payload = {
                "additional_facts": [
                    {
                        "fact": "pgvector 0.7 supports HNSW indexing with cosine distance.",
                        "source_url": "https://github.com/pgvector/pgvector",
                    },
                    {
                        "fact": "Fabricated claim from non-existent site.",
                        "source_url": "https://fabricated.example.invalid/fake",
                    },
                ]
            }
        elif "Quality Evaluation Agent" in sys_text:
            payload = {
                "passed": True,
                "grammar_score": 0.95,
                "meaning_preservation_score": 0.95,
                "original_retention_score": 0.95,
                "issues": [],
                "feedback": "OK",
            }
        else:
            payload = {}

        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=json.dumps(payload)))]
        )


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Search Tester",
            "password": "StrongPassword123!",
        },
    )
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def test_ssrf_and_untrusted_webpage_sanitization():
    assert is_safe_public_url("http://127.0.0.1:8000/secret") is False
    assert is_safe_public_url("http://localhost:5432") is False
    assert is_safe_public_url("http://169.254.169.254/latest/meta-data") is False
    assert is_safe_public_url("http://10.0.0.5/admin") is False
    assert is_safe_public_url("file:///etc/passwd") is False

    cleaned = sanitize_webpage_html(
        "<html><script>alert(1)</script><body><p>Vector index docs</p></body></html>"
    )
    assert "alert(1)" not in cleaned
    assert "Vector index docs" in cleaned

    wrapped = wrap_untrusted_web_content("https://example.com", cleaned)
    assert '<untrusted_web_content source_url="https://example.com">' in wrapped


def test_search_provider_settings_encryption_and_test(client: TestClient):
    headers = _register_and_headers(client, "searchcfg@notepilot.dev")
    raw_key = "tvly-secret-key-1234567890"

    save_res = client.post(
        "/api/settings/search-providers",
        headers=headers,
        json={
            "provider_name": "tavily",
            "api_key": raw_key,
            "auto_search_enabled": True,
            "max_results": 4,
            "search_trigger_mode": "auto",
            "set_as_default": True,
        },
    )
    assert save_res.status_code == 200
    body = save_res.json()
    assert body["has_api_key"] is True
    assert body["masked_api_key"] == "tvly••••7890"
    assert raw_key not in str(body)

    mock_conn = SearchConnectionResult(
        success=True,
        provider_name="tavily",
        message="Connected to Tavily Search successfully.",
        latency_ms=15,
    )
    with patch(
        "app.tools.search.tavily_provider.TavilySearchProvider.test_connection",
        new=AsyncMock(return_value=mock_conn),
    ):
        test_res = client.post(
            "/api/settings/search-providers/tavily/test", headers=headers
        )
    assert test_res.status_code == 200
    assert test_res.json()["success"] is True

    del_res = client.delete("/api/settings/search-providers/tavily", headers=headers)
    assert del_res.status_code == 204


def test_web_research_node_attaches_verified_sources_and_skips_personal_notes(
    client: TestClient,
):
    headers = _register_and_headers(client, "research@notepilot.dev")
    client.post(
        "/api/settings/search-providers",
        headers=headers,
        json={
            "provider_name": "tavily",
            "api_key": "tvly-valid-key-9999",
            "auto_search_enabled": True,
            "max_results": 3,
            "search_trigger_mode": "auto",
            "set_as_default": True,
        },
    )

    research_note = client.post(
        "/api/notes",
        headers=headers,
        json={
            "title": "pgvector HNSW Indexing",
            "content": "<p>Notes on RAG pipelines with PostgreSQL and pgvector HNSW vector search indexing.</p>",
        },
    ).json()

    fake_hits = [
        SearchResult(
            title="pgvector GitHub",
            url="https://github.com/pgvector/pgvector",
            snippet="Open-source vector similarity search for Postgres with HNSW.",
            published_at="2026-01-10",
            provider_name="tavily",
        )
    ]

    resolved = ResolvedLLM(
        provider_name="groq",
        model="llama-3.3-70b-versatile",
        chat_model=FakeSearchAwareChatModel(note_type="research"),
        capabilities=ModelCapabilities(supports_structured_output=False),
    )

    with (
        patch(
            "app.services.enhancement_service.LLMFactory.resolve_for_user",
            return_value=resolved,
        ),
        patch(
            "app.tools.search.tavily_provider.TavilySearchProvider.search",
            new=AsyncMock(return_value=fake_hits),
        ),
        patch(
            "app.agents.nodes.web_research.fetch_webpage_excerpt",
            new=AsyncMock(return_value=None),
        ),
    ):
        res = client.post(
            f"/api/notes/{research_note['id']}/enhance",
            headers=headers,
            json={"web_research": True},
        )

    assert res.status_code == 200
    data = res.json()
    assert len(data["web_sources"]) == 1
    assert data["web_sources"][0]["url"] == "https://github.com/pgvector/pgvector"
    assert len(data["external_additions"]) == 1
    assert "fabricated.example.invalid" not in data["enhanced_content"]
    assert "External Web Research (Attributed Sources)" in data["enhanced_content"]

    # Simple personal reminder should skip web search completely
    personal_note = client.post(
        "/api/notes",
        headers=headers,
        json={"title": "Groceries", "content": "<p>Buy coffee beans.</p>"},
    ).json()

    resolved_personal = ResolvedLLM(
        provider_name="groq",
        model="llama-3.3-70b-versatile",
        chat_model=FakeSearchAwareChatModel(note_type="personal"),
        capabilities=ModelCapabilities(supports_structured_output=False),
    )
    mock_search = AsyncMock(return_value=fake_hits)
    with (
        patch(
            "app.services.enhancement_service.LLMFactory.resolve_for_user",
            return_value=resolved_personal,
        ),
        patch(
            "app.tools.search.tavily_provider.TavilySearchProvider.search",
            new=mock_search,
        ),
    ):
        personal_res = client.post(
            f"/api/notes/{personal_note['id']}/enhance",
            headers=headers,
            json={"web_research": True},
        )

    assert personal_res.status_code == 200
    assert mock_search.await_count == 0
