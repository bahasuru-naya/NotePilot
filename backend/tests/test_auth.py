from fastapi.testclient import TestClient


def test_health_endpoint_reports_groq_default(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["default_llm_provider"] == "groq"


def test_register_login_and_me_flow(client: TestClient):
    register_res = client.post(
        "/api/auth/register",
        json={
            "email": "ada@notepilot.dev",
            "full_name": "Ada Lovelace",
            "password": "StrongPassword123!",
        },
    )
    assert register_res.status_code == 201
    reg_body = register_res.json()
    assert reg_body["access_token"]
    assert reg_body["user"]["email"] == "ada@notepilot.dev"
    assert reg_body["user"]["settings"]["default_llm_provider"] == "groq"

    # Duplicate email rejected
    dup_res = client.post(
        "/api/auth/register",
        json={
            "email": "ada@notepilot.dev",
            "full_name": "Ada Duplicate",
            "password": "StrongPassword123!",
        },
    )
    assert dup_res.status_code == 409

    # Login succeeds
    login_res = client.post(
        "/api/auth/login",
        json={"email": "ada@notepilot.dev", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    # /me returns authenticated user
    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["full_name"] == "Ada Lovelace"


def test_unauthenticated_me_fails(client: TestClient):
    res = client.get("/api/auth/me")
    assert res.status_code == 401
