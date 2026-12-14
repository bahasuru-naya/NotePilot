from fastapi.testclient import TestClient

from app.services.knowledge_service import chunk_note_text


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Knowledge Tester",
            "password": "StrongPassword123!",
        },
    )
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def test_chunk_note_text_splits_long_notes_with_overlap():
    long_body = "\n\n".join(
        f"Paragraph {i}: Reinforcement learning agents optimize cumulative reward using policy gradients."
        for i in range(18)
    )
    chunks = chunk_note_text("RL Study Guide", long_body, max_chars=450, overlap_chars=80)
    assert len(chunks) >= 3
    assert chunks[0].startswith("RL Study Guide")


def test_hybrid_semantic_search_related_notes_and_user_isolation(client: TestClient):
    headers_a = _register_and_headers(client, "kb-a@notepilot.dev")
    headers_b = _register_and_headers(client, "kb-b@notepilot.dev")

    rl_note = client.post(
        "/api/notes",
        headers=headers_a,
        json={
            "title": "Reinforcement Learning Basics",
            "content": "<p>Markov decision processes, Bellman equation, Q-learning, and policy gradient optimization.</p>",
        },
    ).json()
    gd_note = client.post(
        "/api/notes",
        headers=headers_a,
        json={
            "title": "Optimization & Gradient Descent",
            "content": "<p>Stochastic gradient descent, Adam optimizer, learning rate schedules, and Bellman policy updates.</p>",
        },
    ).json()
    # Unrelated note for User B (must NEVER leak to User A)
    client.post(
        "/api/notes",
        headers=headers_b,
        json={
            "title": "Secret Reinforcement Learning Plan",
            "content": "<p>Confidential reinforcement learning benchmark owned by User B.</p>",
        },
    )

    search_res = client.post(
        "/api/knowledge/search",
        headers=headers_a,
        json={"query": "What did I write about reinforcement learning?", "limit": 5},
    )
    assert search_res.status_code == 200
    hits = search_res.json()["results"]
    assert len(hits) >= 1
    assert hits[0]["note_id"] == rl_note["id"]
    # Ensure User B's note is completely isolated
    assert all("Confidential" not in h["snippet"] for h in hits)

    related_res = client.get(
        f"/api/notes/{rl_note['id']}/related",
        headers=headers_a,
    )
    assert related_res.status_code == 200
    related = related_res.json()
    assert any(r["note_id"] == gd_note["id"] for r in related)
    assert all(r["note_id"] != rl_note["id"] for r in related)


def test_embedding_provider_settings_and_reindex(client: TestClient):
    headers = _register_and_headers(client, "embed@notepilot.dev")

    list_res = client.get("/api/settings/embedding-providers", headers=headers)
    assert list_res.status_code == 200
    providers = list_res.json()
    assert any(p["provider_name"] == "local" for p in providers)
    assert any(p["provider_name"] == "openai" for p in providers)

    update_res = client.post(
        "/api/settings/embedding-providers",
        headers=headers,
        json={
            "provider_name": "openai",
            "selected_model": "text-embedding-3-small",
            "api_key": "sk-embed-secret-123456",
        },
    )
    assert update_res.status_code == 200
    openai_cfg = next(
        p for p in update_res.json() if p["provider_name"] == "openai"
    )
    assert openai_cfg["is_default"] is True
    assert openai_cfg["has_api_key"] is True
    assert openai_cfg["masked_api_key"] == "sk-e••••3456"
    assert "sk-embed-secret-123456" not in str(update_res.json())

    # Switch back to local zero-key embeddings and reindex
    client.post(
        "/api/settings/embedding-providers",
        headers=headers,
        json={
            "provider_name": "local",
            "selected_model": "notepilot-local-hash-v1",
        },
    )
    client.post(
        "/api/notes",
        headers=headers,
        json={"title": "Computer Vision", "content": "<p>Convolutional neural networks and ResNet skip connections.</p>"},
    )
    reindex_res = client.post("/api/knowledge/reindex", headers=headers)
    assert reindex_res.status_code == 200
    assert reindex_res.json()["indexed_notes"] == 1
    assert reindex_res.json()["indexed_chunks"] >= 1
