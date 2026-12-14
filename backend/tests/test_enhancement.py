import json
from typing import Any, List, Optional
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.providers.base import ModelCapabilities
from app.providers.factory import ResolvedLLM


class DeterministicFakeChatModel(BaseChatModel):
    """
    Deterministic fake BaseChatModel for testing the real LangGraph workflow,
    including classification, enhancement, evaluation failure->revision loop, and pass.
    """

    fail_first_evaluation: bool = False
    eval_calls: int = 0
    note_type_to_return: str = "technical"

    @property
    def _llm_type(self) -> str:
        return "deterministic-fake"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        sys_text = str(messages[0].content)
        if "Note Classification Agent" in sys_text:
            payload = {
                "note_type": self.note_type_to_return,
                "detected_topics": ["attention", "transformers"],
            }
        elif "Note Enhancement Engine" in sys_text:
            payload = {
                "enhanced_content": "<h2>Self-Attention</h2><p>Corrected grammar: Scaled dot-product attention computes weighted values.</p>",
                "summary_short": "Concise overview of self-attention.",
                "summary_detailed": "Detailed summary explaining queries, keys, and values.",
                "key_takeaways": ["Attention weights scale by sqrt(d_k)."],
                "concept_explanations": [
                    {
                        "term": "d_k",
                        "explanation": "Dimension of the key vectors.",
                    }
                ],
                "extracted_entities": [
                    {
                        "name": "Self-Attention",
                        "entity_type": "algorithm",
                        "description": "Sequence weighting mechanism",
                    }
                ],
                "extracted_tasks": [
                    {
                        "title": "Implement scaled dot-product attention",
                        "priority": "high",
                    }
                ],
                "generated_flashcards": [
                    {
                        "front": "Why divide by sqrt(d_k)?",
                        "back": "To prevent large dot products from pushing softmax into small-gradient regions.",
                        "difficulty": "medium",
                    }
                ],
            }
        elif "Quality Evaluation Agent" in sys_text:
            self.eval_calls += 1
            if self.fail_first_evaluation and self.eval_calls == 1:
                payload = {
                    "passed": False,
                    "grammar_score": 0.6,
                    "meaning_preservation_score": 0.7,
                    "original_retention_score": 0.65,
                    "issues": ["Clarify scaling factor formula."],
                    "feedback": "Include explicit scaling factor explanation.",
                }
            else:
                payload = {
                    "passed": True,
                    "grammar_score": 0.96,
                    "meaning_preservation_score": 0.98,
                    "original_retention_score": 0.97,
                    "issues": [],
                    "feedback": "High quality and faithful to original.",
                }
        else:
            payload = {}

        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=json.dumps(payload)))]
        )


def _register_and_create_note(client: TestClient, email: str, content: str):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Agent Tester",
            "password": "StrongPassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    note_res = client.post(
        "/api/notes",
        headers=headers,
        json={
            "title": "Attention Mechanism Notes",
            "content": content,
            "note_type": "general",
        },
    )
    return headers, note_res.json()


def test_langgraph_enhancement_with_revision_loop_and_hitl_approval(
    client: TestClient,
):
    headers, note = _register_and_create_note(
        client,
        "enhance@notepilot.dev",
        "<p>Self attention weight query key value scaled by sqrt dk.</p>",
    )
    note_id = note["id"]
    fake_llm = DeterministicFakeChatModel(fail_first_evaluation=True)
    resolved = ResolvedLLM(
        provider_name="groq",
        model="llama-3.3-70b-versatile",
        chat_model=fake_llm,
        capabilities=ModelCapabilities(supports_structured_output=False),
    )

    with patch(
        "app.services.enhancement_service.LLMFactory.resolve_for_user",
        return_value=resolved,
    ):
        enh_res = client.post(
            f"/api/notes/{note_id}/enhance",
            headers=headers,
            json={
                "grammar": True,
                "structure": True,
                "concepts": True,
                "generate_flashcards": True,
                "max_iterations": 2,
            },
        )

    assert enh_res.status_code == 200
    body = enh_res.json()
    assert body["status"] == "awaiting_approval"
    assert body["llm_provider"] == "groq"
    assert body["iteration_count"] == 2  # Failed 1st eval -> revised -> passed 2nd
    assert body["evaluation_results"]["passed"] is True
    assert "AI Concept Clarifications" in body["enhanced_content"]
    assert len(body["steps"]) >= 6

    # Original and current_content must NOT be overwritten before HITL approval
    note_before = client.get(f"/api/notes/{note_id}", headers=headers).json()
    assert note_before["original_content"] == "<p>Self attention weight query key value scaled by sqrt dk.</p>"
    assert note_before["current_content"] == "<p>Self attention weight query key value scaled by sqrt dk.</p>"

    # Approve enhancement -> creates ai_enhanced version while keeping original_content
    approve_res = client.post(
        f"/api/notes/{note_id}/approve",
        headers=headers,
        json={"mode": "accept_all", "apply_entities": True, "apply_tasks": True, "apply_flashcards": True},
    )
    assert approve_res.status_code == 200
    approved_note = approve_res.json()
    assert approved_note["original_content"] == "<p>Self attention weight query key value scaled by sqrt dk.</p>"
    assert "Self-Attention" in approved_note["current_content"]
    assert approved_note["enhancement_status"] == "approved"

    versions = client.get(f"/api/notes/{note_id}/versions", headers=headers).json()
    assert versions[0]["version_type"] == "ai_enhanced"


def test_langgraph_sse_stream_and_hitl_reject_keeps_original(client: TestClient):
    headers, note = _register_and_create_note(
        client,
        "reject@notepilot.dev",
        "<p>Buy milk tomorrow morning.</p>",
    )
    note_id = note["id"]
    fake_llm = DeterministicFakeChatModel(note_type_to_return="personal")
    resolved = ResolvedLLM(
        provider_name="groq",
        model="llama-3.3-70b-versatile",
        chat_model=fake_llm,
        capabilities=ModelCapabilities(supports_structured_output=False),
    )

    with patch(
        "app.services.enhancement_service.LLMFactory.resolve_for_user",
        return_value=resolved,
    ):
        stream_res = client.post(
            f"/api/notes/{note_id}/enhance?stream=true",
            headers=headers,
            json={"grammar": True, "concepts": True},
        )

    assert stream_res.status_code == 200
    assert "text/event-stream" in stream_res.headers["content-type"]
    assert "classification" in stream_res.text
    assert '"type": "completed"' in stream_res.text

    # Reject enhancement -> original and current remain untouched
    reject_res = client.post(
        f"/api/notes/{note_id}/reject",
        headers=headers,
        json={"reason": "Keep simple personal note"},
    )
    assert reject_res.status_code == 200
    rejected = reject_res.json()
    assert rejected["enhancement_status"] == "rejected"
    assert rejected["current_content"] == "<p>Buy milk tomorrow morning.</p>"
    assert rejected["original_content"] == "<p>Buy milk tomorrow morning.</p>"
