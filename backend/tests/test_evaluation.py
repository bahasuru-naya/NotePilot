import json
from pathlib import Path
from typing import Any, List, Optional
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.agents.utils import strip_html
from app.providers.base import ModelCapabilities
from app.providers.factory import ResolvedLLM

EVAL_DATASET_PATH = Path(__file__).parent / "eval" / "evaluation_dataset.json"


class EvalFakeChatModel(BaseChatModel):
    provider_label: str = "groq"

    @property
    def _llm_type(self) -> str:
        return f"eval-fake-{self.provider_label}"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        sys_text = str(messages[0].content)
        user_text = str(messages[-1].content)

        if "Note Classification Agent" in sys_text:
            if "groceries" in user_text.lower():
                payload = {"note_type": "personal", "detected_topics": ["errands"]}
            elif "postgresql 16" in user_text.lower():
                payload = {"note_type": "project", "detected_topics": ["postgresql", "pgvector"]}
            else:
                payload = {"note_type": "technical", "detected_topics": ["attention", "transformers"]}
        elif "Note Enhancement Engine" in sys_text:
            if "postgresql 16" in user_text.lower():
                payload = {
                    "enhanced_content": (
                        "<p>PostgreSQL 16 with pgvector handles 1536-dim embeddings. "
                        "Target p95 latency is under 120ms. Owner: Maya.</p>"
                    ),
                    "summary_short": "Architecture review summary.",
                    "extracted_tasks": [{"title": "Verify p95 latency under 120ms", "assignee": "Maya", "priority": "high"}],
                }
            elif "groceries" in user_text.lower():
                payload = {
                    "enhanced_content": "<p>Pick up groceries and call mom at 7pm.</p>",
                    "summary_short": "Evening errands.",
                }
            else:
                payload = {
                    "enhanced_content": (
                        "<h2>Transformer Self-Attention</h2>"
                        "<p>Self-attention weights query, key, and value, dividing by square root of d_k to stabilize gradient flow.</p>"
                    ),
                    "summary_short": "Self-attention scaling explanation.",
                }
        elif "Quality Evaluation Agent" in sys_text:
            payload = {
                "passed": True,
                "grammar_score": 0.97,
                "meaning_preservation_score": 0.98,
                "original_retention_score": 0.99,
                "issues": [],
                "feedback": "Consistent and accurate.",
            }
        else:
            payload = {}

        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=json.dumps(payload)))]
        )


def test_evaluation_dataset_across_providers_and_observability(client: TestClient):
    dataset = json.loads(EVAL_DATASET_PATH.read_text(encoding="utf-8"))
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "eval@notepilot.dev",
            "full_name": "Eval Engineer",
            "password": "StrongPassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Compare two providers ("groq" and "openai") on the same dataset cases
    for provider_name, model_name in [
        ("groq", "llama-3.3-70b-versatile"),
        ("openai", "gpt-4o-mini"),
    ]:
        resolved = ResolvedLLM(
            provider_name=provider_name,
            model=model_name,
            chat_model=EvalFakeChatModel(provider_label=provider_name),
            capabilities=ModelCapabilities(supports_structured_output=False),
        )
        for case in dataset:
            if case["category"] == "retrieval_accuracy":
                continue

            note = client.post(
                "/api/notes",
                headers=headers,
                json={"title": case["title"], "content": case["content"]},
            ).json()

            mock_search = AsyncMock(return_value=[])
            with (
                patch(
                    "app.services.enhancement_service.LLMFactory.resolve_for_user",
                    return_value=resolved,
                ),
                patch(
                    "app.tools.search.tavily_provider.TavilySearchProvider.search",
                    new=mock_search,
                ),
            ):
                res = client.post(
                    f"/api/notes/{note['id']}/enhance",
                    headers=headers,
                    json=case["options"],
                )

            assert res.status_code == 200
            body = res.json()
            assert body["note_type"] == case["expected_note_type"]
            assert body["evaluation_results"]["passed"] is True
            assert body["evaluation_results"]["meaning_preservation_score"] >= 0.9
            plain_enh = strip_html(body["enhanced_content"]).lower()
            for term in case["required_terms"]:
                assert term.lower() in plain_enh

            if case.get("expect_web_search_skipped"):
                assert mock_search.await_count == 0

    # Retrieval accuracy evaluation case
    retrieval_case = next(
        c for c in dataset if c["category"] == "retrieval_accuracy"
    )
    for item in retrieval_case["corpus"]:
        client.post("/api/notes", headers=headers, json=item)

    search_res = client.post(
        "/api/knowledge/search",
        headers=headers,
        json={"query": retrieval_case["query"], "limit": 5},
    )
    assert search_res.status_code == 200
    assert search_res.json()["results"][0]["title"] == retrieval_case["expected_top_title"]

    # Observability endpoint tracks multi-provider executions
    obs_res = client.get("/api/observability/executions", headers=headers)
    assert obs_res.status_code == 200
    execs = obs_res.json()
    providers_seen = {e["llm_provider"] for e in execs}
    assert {"groq", "openai"} <= providers_seen
