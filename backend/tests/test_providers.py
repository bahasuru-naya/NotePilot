from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.provider import EncryptedProviderCredential
from app.models.user import User
from app.providers.base import ConnectionTestResult
from app.providers.factory import LLMFactory


def _register_headers(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Provider Tester",
            "password": "StrongPassword123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_groq_is_default_with_no_preloaded_api_key(client: TestClient):
    headers = _register_headers(client, "groqdefault@notepilot.dev")
    res = client.get("/api/settings/llm-providers", headers=headers)
    assert res.status_code == 200
    providers = res.json()
    assert [p["provider_name"] for p in providers] == [
        "groq",
        "openai",
        "anthropic",
        "gemini",
        "ollama",
    ]
    groq = providers[0]
    assert groq["is_default"] is True
    assert groq["has_api_key"] is False
    assert groq["masked_api_key"] is None
    assert groq["last_test_status"] == "untested"


def test_save_encrypt_mask_switch_and_delete_provider_credentials(
    client: TestClient, db_session: Session
):
    headers = _register_headers(client, "vault@notepilot.dev")
    secret_groq = "gsk_super_secret_test_key_998877"
    secret_openai = "sk-openai-super-secret-key-112233"

    # Save Groq key
    save_res = client.post(
        "/api/settings/llm-providers",
        headers=headers,
        json={
            "provider_name": "groq",
            "selected_model": "llama-3.3-70b-versatile",
            "api_key": secret_groq,
            "temperature": 0.2,
            "max_tokens": 4096,
            "set_as_default": True,
        },
    )
    assert save_res.status_code == 200
    body = save_res.json()
    assert body["has_api_key"] is True
    assert body["masked_api_key"] == "gsk_••••8877"
    assert secret_groq not in str(body)

    # Confirm DB stores ciphertext, not plaintext
    user = db_session.scalar(
        select(User).where(User.email == "vault@notepilot.dev")
    )
    cred = db_session.scalar(
        select(EncryptedProviderCredential).where(
            EncryptedProviderCredential.user_id == user.id,
            EncryptedProviderCredential.provider_name == "groq",
        )
    )
    assert cred is not None
    assert secret_groq.encode("utf-8") not in cred.encrypted_api_key

    # Resolve dynamically via LLMFactory for Groq
    resolved_groq = LLMFactory.resolve_for_user(db_session, user.id)
    assert resolved_groq.provider_name == "groq"
    assert resolved_groq.model == "llama-3.3-70b-versatile"
    assert resolved_groq.capabilities.supports_tool_calling is True

    # Save OpenAI and switch default provider
    client.post(
        "/api/settings/llm-providers",
        headers=headers,
        json={
            "provider_name": "openai",
            "selected_model": "gpt-4o-mini",
            "api_key": secret_openai,
            "set_as_default": False,
        },
    )
    switch_res = client.put(
        "/api/settings/llm-providers/default",
        headers=headers,
        json={"provider_name": "openai", "selected_model": "gpt-4o"},
    )
    assert switch_res.status_code == 200
    assert switch_res.json()["is_default"] is True
    assert switch_res.json()["selected_model"] == "gpt-4o"

    # LLMFactory now resolves OpenAI dynamically without changing code
    resolved_openai = LLMFactory.resolve_for_user(db_session, user.id)
    assert resolved_openai.provider_name == "openai"
    assert resolved_openai.model == "gpt-4o"
    assert resolved_openai.capabilities.supports_vision is True

    # Delete Groq credential
    del_res = client.delete("/api/settings/llm-providers/groq", headers=headers)
    assert del_res.status_code == 204
    list_res = client.get("/api/settings/llm-providers", headers=headers)
    groq_after = next(
        p for p in list_res.json() if p["provider_name"] == "groq"
    )
    assert groq_after["has_api_key"] is False
    assert groq_after["masked_api_key"] is None


def test_provider_connection_test_and_ollama_base_url(client: TestClient):
    headers = _register_headers(client, "conn@notepilot.dev")
    client.post(
        "/api/settings/llm-providers",
        headers=headers,
        json={
            "provider_name": "ollama",
            "selected_model": "llama3.2",
            "base_url": "http://localhost:11434",
            "set_as_default": True,
        },
    )

    mock_result = ConnectionTestResult(
        success=True,
        provider_name="ollama",
        model="llama3.2",
        message="Connected to Ollama at http://localhost:11434.",
        latency_ms=12,
        discovered_models=["llama3.2", "mistral"],
    )
    with patch(
        "app.providers.ollama_provider.OllamaProvider.test_connection",
        new=AsyncMock(return_value=mock_result),
    ):
        test_res = client.post(
            "/api/settings/llm-providers/ollama/test", headers=headers
        )

    assert test_res.status_code == 200
    assert test_res.json()["success"] is True

    list_res = client.get("/api/settings/llm-providers", headers=headers)
    ollama = next(p for p in list_res.json() if p["provider_name"] == "ollama")
    assert ollama["last_test_status"] == "connected"
    assert ollama["is_default"] is True


def test_capability_checks_distinguish_models():
    groq = LLMFactory.get_provider("groq")
    assert groq.get_capabilities("openai/gpt-oss-120b").supports_structured_output is True
    assert groq.get_capabilities("openai/gpt-oss-safeguard-20b").supports_tool_calling is False

    ollama = LLMFactory.get_provider("ollama")
    assert ollama.get_capabilities("custom-unlisted-model").supports_structured_output is False
