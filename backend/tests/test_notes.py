from fastapi.testclient import TestClient


def _register_and_auth_headers(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_note_crud_preserves_original_and_versions(client: TestClient):
    headers = _register_and_auth_headers(client, "notes@notepilot.dev")

    create_res = client.post(
        "/api/notes",
        headers=headers,
        json={
            "title": "Transformer Attention Notes",
            "content": "<p>Original lecture draft on self-attention.</p>",
            "note_type": "lecture",
            "tags": ["transformers", "nlp"],
        },
    )
    assert create_res.status_code == 201
    note = create_res.json()
    note_id = note["id"]
    assert note["original_content"] == "<p>Original lecture draft on self-attention.</p>"
    assert note["current_content"] == "<p>Original lecture draft on self-attention.</p>"
    assert sorted(t["name"] for t in note["tags"]) == ["nlp", "transformers"]

    # Update current_content with save_version=True -> original_content MUST remain untouched
    update_res = client.put(
        f"/api/notes/{note_id}",
        headers=headers,
        json={
            "title": "Transformer Attention Notes (Updated)",
            "content": "<p>Edited notes with scaled dot-product formula.</p>",
            "is_favorite": True,
            "save_version": True,
        },
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["original_content"] == "<p>Original lecture draft on self-attention.</p>"
    assert updated["current_content"] == "<p>Edited notes with scaled dot-product formula.</p>"
    assert updated["is_favorite"] is True

    # Version history has v1 (original) and v2 (user_edit)
    versions_res = client.get(f"/api/notes/{note_id}/versions", headers=headers)
    assert versions_res.status_code == 200
    versions = versions_res.json()
    assert len(versions) == 2
    assert versions[0]["version_number"] == 2
    assert versions[1]["version_number"] == 1
    assert versions[1]["version_type"] == "original"

    # Restore v1
    v1_id = versions[1]["id"]
    restore_res = client.post(
        f"/api/notes/{note_id}/versions/{v1_id}/restore", headers=headers
    )
    assert restore_res.status_code == 200
    restored = restore_res.json()
    assert restored["current_content"] == "<p>Original lecture draft on self-attention.</p>"

    # Dashboard summary reflects note counts
    dash_res = client.get("/api/notes/dashboard/summary", headers=headers)
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["total_notes"] == 1
    assert dash["favorite_notes"] == 1
    assert dash["default_llm_provider"] == "groq"


def test_user_isolation_blocks_cross_user_note_access(client: TestClient):
    owner_headers = _register_and_auth_headers(client, "owner@notepilot.dev")
    other_headers = _register_and_auth_headers(client, "other@notepilot.dev")

    create_res = client.post(
        "/api/notes",
        headers=owner_headers,
        json={"title": "Private Note", "content": "Secret research"},
    )
    note_id = create_res.json()["id"]

    get_other = client.get(f"/api/notes/{note_id}", headers=other_headers)
    assert get_other.status_code == 404

    del_other = client.delete(f"/api/notes/{note_id}", headers=other_headers)
    assert del_other.status_code == 404
