from typing import List, Optional

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.providers.base import ConnectionTestResult
from app.schemas.provider import (
    LLMProviderSummary,
    LLMProviderTestRequest,
    LLMProviderUpdateRequest,
    LLMProviderUpsertRequest,
    SetDefaultProviderRequest,
)
from app.services.provider_service import ProviderSettingsService

router = APIRouter(prefix="/api/settings/llm-providers", tags=["llm-providers"])


@router.get("", response_model=List[LLMProviderSummary])
def list_llm_providers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all supported LLM providers with masked credential metadata."""
    return ProviderSettingsService(db).list_providers(current_user.id)


@router.post("", response_model=LLMProviderSummary)
def save_llm_provider(
    payload: LLMProviderUpsertRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save or update provider configuration and encrypt its API key."""
    return ProviderSettingsService(db).upsert_provider(current_user.id, payload)


@router.put("/default", response_model=LLMProviderSummary)
def set_default_llm_provider(
    payload: SetDefaultProviderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Switch the user's active default LLM provider and model immediately."""
    return ProviderSettingsService(db).set_default(current_user.id, payload)


@router.put("/{provider}", response_model=LLMProviderSummary)
def update_llm_provider(
    provider: str,
    payload: LLMProviderUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update provider model, parameters, or replace encrypted API key."""
    return ProviderSettingsService(db).update_provider(
        current_user.id, provider, payload
    )


@router.delete("/{provider}", status_code=status.HTTP_204_NO_CONTENT)
def delete_llm_provider_credentials(
    provider: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete stored encrypted API key credentials for a provider."""
    ProviderSettingsService(db).delete_credentials(current_user.id, provider)


@router.post("/{provider}/test", response_model=ConnectionTestResult)
async def test_llm_provider_connection(
    provider: str,
    payload: Optional[LLMProviderTestRequest] = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Test connectivity and credential validity for an LLM provider."""
    return await ProviderSettingsService(db).test_connection(
        current_user.id, provider, payload
    )
