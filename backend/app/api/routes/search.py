from typing import List, Optional

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.search import (
    SearchProviderSummary,
    SearchProviderTestRequest,
    SearchProviderUpsertRequest,
)
from app.services.search_service import SearchSettingsService
from app.tools.search.base import SearchConnectionResult

router = APIRouter(
    prefix="/api/settings/search-providers", tags=["search-providers"]
)


@router.get("", response_model=List[SearchProviderSummary])
def list_search_providers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List supported Web Search providers and masked credential metadata."""
    return SearchSettingsService(db).list_providers(current_user.id)


@router.post("", response_model=SearchProviderSummary)
def save_search_provider(
    payload: SearchProviderUpsertRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save Web Search configuration and encrypt its API key."""
    return SearchSettingsService(db).upsert_provider(current_user.id, payload)


@router.post("/{provider}/test", response_model=SearchConnectionResult)
async def test_search_provider(
    provider: str,
    payload: Optional[SearchProviderTestRequest] = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Test Web Search provider API key validity."""
    return await SearchSettingsService(db).test_connection(
        current_user.id, provider, payload
    )


@router.delete("/{provider}", status_code=status.HTTP_204_NO_CONTENT)
def delete_search_credentials(
    provider: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove stored encrypted Web Search API key."""
    SearchSettingsService(db).delete_credentials(current_user.id, provider)
