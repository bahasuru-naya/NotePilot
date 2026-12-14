import logging

from fastapi.testclient import TestClient

from app.core.logging import SecretRedactingFilter


def _reg(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Security Auditor",
            "password": "StrongPassword123!",
        },
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_secret_redacting_log_filter_strips_tokens():
    filt = SecretRedactingFilter()
    record = logging.LogRecord(
        name="notepilot",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Attempt with gsk_1234567890abcdef and sk-abcdef1234567890 and tvly-abcdef123456 and Bearer eyJhbGciOiJIUzI1NiJ9",
        args=(),
        exc_info=None,
    )
    filt.filter(record)
    assert "gsk_1234567890abcdef" not in record.msg
    assert "sk-abcdef1234567890" not in record.msg
    assert "tvly-abcdef123456" not in record.msg
    assert "eyJhbGciOiJIUzI1NiJ9" not in record.msg
    assert "[REDACTED]" in record.msg


def test_security_headers_present_on_responses(client: TestClient):
    res = client.get("/api/health")
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"


def test_cross_user_isolation_across_all_modules(client: TestClient):
    owner = _reg(client, "sec-owner@notepilot.dev")
    attacker = _reg(client, "sec-attacker@notepilot.dev")

    note = client.post(
        "/api/notes",
        headers=owner,
        json={"title": "Owner Secret", "content": "<p>Confidential</p>"},
    ).json()
    task = client.post(
        "/api/tasks",
        headers=owner,
        json={"title": "Owner Private Task", "priority": "high"},
    ).json()

    # Attacker cannot read, modify, enhance, approve, or delete owner's resources
    assert client.get(f"/api/notes/{note['id']}", headers=attacker).status_code == 404
    assert client.get(f"/api/notes/{note['id']}/versions", headers=attacker).status_code == 404
    assert client.get(f"/api/notes/{note['id']}/related", headers=attacker).status_code == 404
    assert client.post(f"/api/notes/{note['id']}/approve", headers=attacker, json={}).status_code == 404
    assert client.post(f"/api/notes/{note['id']}/reject", headers=attacker, json={}).status_code == 404
    assert client.put(f"/api/tasks/{task['id']}", headers=attacker, json={"status": "completed"}).status_code == 404
    assert client.delete(f"/api/tasks/{task['id']}", headers=attacker).status_code == 404


def test_upload_validation_blocks_oversized_and_disallowed_files(client: TestClient):
    headers = _reg(client, "uploadsec@notepilot.dev")

    # Path traversal filename gets sanitized cleanly for .txt
    ok_res = client.post(
        "/api/notes/import",
        headers=headers,
        files={"file": ("../../etc/notes_safe.txt", b"Clean note content", "text/plain")},
    )
    assert ok_res.status_code == 201
    assert ".." not in ok_res.json()["title"]

    # Disallowed script upload rejected
    bad_ext = client.post(
        "/api/notes/import",
        headers=headers,
        files={"file": ("payload.py", b"import os; os.system('id')", "text/x-python")},
    )
    assert bad_ext.status_code == 400

    # Oversized upload (>10MB) rejected
    oversized = client.post(
        "/api/notes/import",
        headers=headers,
        files={"file": ("huge.txt", b"a" * (10 * 1024 * 1024 + 50), "text/plain")},
    )
    assert oversized.status_code == 413


def test_api_keys_never_returned_in_settings_responses(client: TestClient):
    headers = _reg(client, "keyleak@notepilot.dev")
    raw_llm = "gsk_never_return_this_full_secret_0001"
    raw_search = "tvly-never-return-this-search-secret-0002"
    raw_embed = "sk-never-return-this-embed-secret-0003"

    client.post(
        "/api/settings/llm-providers",
        headers=headers,
        json={"provider_name": "groq", "selected_model": "llama-3.3-70b-versatile", "api_key": raw_llm},
    )
    client.post(
        "/api/settings/search-providers",
        headers=headers,
        json={"provider_name": "tavily", "api_key": raw_search},
    )
    client.post(
        "/api/settings/embedding-providers",
        headers=headers,
        json={"provider_name": "openai", "selected_model": "text-embedding-3-small", "api_key": raw_embed},
    )

    for url, secret in [
        ("/api/settings/llm-providers", raw_llm),
        ("/api/settings/search-providers", raw_search),
        ("/api/settings/embedding-providers", raw_embed),
    ]:
        resp = client.get(url, headers=headers)
        assert resp.status_code == 200
        assert secret not in resp.text
