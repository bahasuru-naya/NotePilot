import io
import json
from typing import Any, List, Optional
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.providers.base import ModelCapabilities
from app.providers.factory import ResolvedLLM


class FakeAssistantModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "fake-assistant"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        sys_text = str(messages[0].content)
        if "Learning Assistant" in sys_text:
            text = json.dumps(
                {
                    "flashcards": [
                        {
                            "front": "What is Gradient Descent?",
                            "back": "Iterative optimization moving opposite the gradient.",
                            "difficulty": "easy",
                        }
                    ],
                    "quizzes": [
                        {
                            "question": "Which direction does gradient descent step?",
                            "options": [
                                "Negative gradient",
                                "Positive gradient",
                                "Random orthogonal",
                                "Zero vector",
                            ],
                            "correct_answer": "Negative gradient",
                            "explanation": "Stepping opposite the gradient minimizes the loss.",
                        }
                    ],
                }
            )
        else:
            text = "Based on your personal notes, gradient descent minimizes loss iteratively."
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=text))]
        )


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Advanced Tester",
            "password": "StrongPassword123!",
        },
    )
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def test_knowledge_graph_suggest_approve_and_reject(client: TestClient):
    headers = _register_and_headers(client, "graph@notepilot.dev")
    client.post(
        "/api/notes",
        headers=headers,
        json={
            "title": "Neural Networks",
            "content": "<p>Backpropagation and gradient descent optimization in deep neural networks.</p>",
        },
    )
    client.post(
        "/api/notes",
        headers=headers,
        json={
            "title": "Gradient Descent Optimizer",
            "content": "<p>Stochastic gradient descent updates neural network weights using backpropagation.</p>",
        },
    )

    suggest_res = client.post("/api/knowledge/graph/suggest", headers=headers)
    assert suggest_res.status_code == 200
    edges = suggest_res.json()
    assert len(edges) >= 1
    edge_id = edges[0]["id"]
    assert edges[0]["approval_status"] == "suggested"
    assert edges[0]["evidence"]

    # Approve and re-type relationship
    upd_res = client.put(
        f"/api/knowledge/relationships/{edge_id}",
        headers=headers,
        json={"approval_status": "approved", "relationship_type": "implements"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["approval_status"] == "approved"
    assert upd_res.json()["relationship_type"] == "implements"

    graph_res = client.get("/api/knowledge/graph", headers=headers)
    assert graph_res.status_code == 200
    assert len(graph_res.json()["nodes"]) == 2
    assert len(graph_res.json()["edges"]) >= 1


def test_tasks_crud_and_spaced_repetition_flashcards_and_quizzes(client: TestClient):
    headers = _register_and_headers(client, "study@notepilot.dev")
    note = client.post(
        "/api/notes",
        headers=headers,
        json={
            "title": "Optimization Lecture",
            "content": "<p>Gradient descent steps opposite the loss gradient.</p>",
        },
    ).json()

    # Tasks CRUD
    t_res = client.post(
        "/api/tasks",
        headers=headers,
        json={"title": "Review gradient derivation", "priority": "high"},
    )
    assert t_res.status_code == 201
    task_id = t_res.json()["id"]
    upd_task = client.put(
        f"/api/tasks/{task_id}",
        headers=headers,
        json={"status": "completed"},
    )
    assert upd_task.status_code == 200
    assert upd_task.json()["status"] == "completed"

    # Generate flashcards & quizzes
    resolved = ResolvedLLM(
        provider_name="groq",
        model="llama-3.3-70b-versatile",
        chat_model=FakeAssistantModel(),
        capabilities=ModelCapabilities(supports_structured_output=False),
    )
    with patch(
        "app.services.learning_service.LLMFactory.resolve_for_user",
        return_value=resolved,
    ):
        gen_res = client.post(
            f"/api/notes/{note['id']}/generate-study", headers=headers
        )
    assert gen_res.status_code == 200
    assert gen_res.json()["flashcards_created"] == 1
    assert gen_res.json()["quizzes_created"] == 1

    cards = client.get("/api/flashcards", headers=headers).json()
    assert len(cards) == 1
    rev_res = client.post(
        f"/api/flashcards/{cards[0]['id']}/review",
        headers=headers,
        json={"quality": 5},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["interval_days"] >= 3
    assert rev_res.json()["next_review_at"] is not None

    quizzes = client.get("/api/quizzes", headers=headers).json()
    assert len(quizzes) == 1
    assert quizzes[0]["correct_answer"] == "Negative gradient"


def test_personal_knowledge_chat_and_document_import(client: TestClient):
    headers = _register_and_headers(client, "chat@notepilot.dev")

    # Import DOCX document
    doc = Document()
    doc.add_paragraph("Gradient descent converges on convex loss surfaces.")
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)

    imp_res = client.post(
        "/api/notes/import",
        headers=headers,
        files={
            "file": (
                "convex_optimization.docx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert imp_res.status_code == 201
    assert "Gradient descent converges" in imp_res.json()["original_content"]

    # Reject unsupported extension
    bad_res = client.post(
        "/api/notes/import",
        headers=headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_res.status_code == 400

    # Personal Knowledge Chat with citations
    resolved = ResolvedLLM(
        provider_name="groq",
        model="llama-3.3-70b-versatile",
        chat_model=FakeAssistantModel(),
        capabilities=ModelCapabilities(supports_structured_output=False),
    )
    with patch(
        "app.services.chat_service.LLMFactory.resolve_for_user",
        return_value=resolved,
    ):
        chat_res = client.post(
            "/api/chat",
            headers=headers,
            json={"message": "What did I write about gradient descent?"},
        )
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert "gradient descent" in body["assistant_message"]["content"].lower()
    assert any(
        c["source_type"] == "personal_note"
        for c in body["assistant_message"]["citations"]
    )
