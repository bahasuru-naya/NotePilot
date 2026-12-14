from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret, encrypt_secret
from app.models.provider import EncryptedProviderCredential, SearchProviderConfig
from app.models.user import UserSettings
from app.schemas.search import (
    SearchProviderSummary,
    SearchProviderTestRequest,
    SearchProviderUpsertRequest,
)
from app.tools.search.base import SearchConnectionResult
from app.tools.search.factory import SearchProviderFactory


class SearchSettingsService:
    """Manages user-scoped Web Search provider configs and AES-256-GCM credentials."""

    def __init__(self, db: Session):
        self.db = db

    def list_providers(self, user_id: UUID) -> List[SearchProviderSummary]:
        configs = {
            c.provider_name: c
            for c in self.db.scalars(
                select(SearchProviderConfig).where(
                    SearchProviderConfig.user_id == user_id
                )
            ).all()
        }
        creds = {
            c.provider_name: c
            for c in self.db.scalars(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "search",
                )
            ).all()
        }

        has_default = any(c.is_default for c in configs.values())
        summaries: List[SearchProviderSummary] = []

        for provider in SearchProviderFactory.list_providers():
            cfg = configs.get(provider.provider_name)
            cred = creds.get(provider.provider_name)
            summaries.append(
                SearchProviderSummary(
                    provider_name=provider.provider_name,
                    display_name=provider.display_name,
                    is_default=(
                        cfg.is_default
                        if cfg
                        else (not has_default and provider.provider_name == "tavily")
                    ),
                    auto_search_enabled=cfg.auto_search_enabled if cfg else False,
                    max_results=cfg.max_results if cfg else 5,
                    search_trigger_mode=cfg.search_trigger_mode if cfg else "auto",
                    has_api_key=cred is not None,
                    masked_api_key=cred.masked_hint if cred else None,
                    last_test_status=cfg.last_test_status if cfg else "untested",
                )
            )
        return summaries

    def upsert_provider(
        self, user_id: UUID, payload: SearchProviderUpsertRequest
    ) -> SearchProviderSummary:
        try:
            provider = SearchProviderFactory.get_provider(payload.provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        cfg = self.db.scalar(
            select(SearchProviderConfig).where(
                SearchProviderConfig.user_id == user_id,
                SearchProviderConfig.provider_name == provider.provider_name,
            )
        )
        if not cfg:
            cfg = SearchProviderConfig(
                user_id=user_id,
                provider_name=provider.provider_name,
                auto_search_enabled=payload.auto_search_enabled,
                max_results=payload.max_results,
                search_trigger_mode=payload.search_trigger_mode,
                is_default=payload.set_as_default,
            )
            self.db.add(cfg)
            self.db.flush()
        else:
            cfg.auto_search_enabled = payload.auto_search_enabled
            cfg.max_results = payload.max_results
            cfg.search_trigger_mode = payload.search_trigger_mode

        if payload.api_key and payload.api_key.strip():
            ciphertext, nonce, masked = encrypt_secret(payload.api_key.strip())
            cred = self.db.scalar(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "search",
                    EncryptedProviderCredential.provider_name == provider.provider_name,
                )
            )
            if not cred:
                self.db.add(
                    EncryptedProviderCredential(
                        user_id=user_id,
                        provider_type="search",
                        provider_name=provider.provider_name,
                        encrypted_api_key=ciphertext,
                        nonce=nonce,
                        masked_hint=masked,
                    )
                )
            else:
                cred.encrypted_api_key = ciphertext
                cred.nonce = nonce
                cred.masked_hint = masked
                cred.key_version += 1
            cfg.last_test_status = "untested"

        if payload.set_as_default:
            for item in self.db.scalars(
                select(SearchProviderConfig).where(
                    SearchProviderConfig.user_id == user_id
                )
            ).all():
                item.is_default = item.provider_name == provider.provider_name

        settings = self.db.scalar(
            select(UserSettings).where(UserSettings.user_id == user_id)
        )
        if settings:
            settings.auto_web_research = payload.auto_search_enabled

        self.db.commit()
        for item in self.list_providers(user_id):
            if item.provider_name == provider.provider_name:
                return item
        raise HTTPException(status_code=404, detail="Search provider not found.")

    async def test_connection(
        self,
        user_id: UUID,
        provider_name: str,
        payload: Optional[SearchProviderTestRequest] = None,
    ) -> SearchConnectionResult:
        try:
            provider = SearchProviderFactory.get_provider(provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        api_key: Optional[str] = (
            payload.api_key.strip()
            if payload and payload.api_key and payload.api_key.strip()
            else None
        )
        if not api_key:
            cred = self.db.scalar(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "search",
                    EncryptedProviderCredential.provider_name == provider.provider_name,
                )
            )
            if cred:
                api_key = decrypt_secret(cred.encrypted_api_key, cred.nonce)

        result = await provider.test_connection(api_key)
        cfg = self.db.scalar(
            select(SearchProviderConfig).where(
                SearchProviderConfig.user_id == user_id,
                SearchProviderConfig.provider_name == provider.provider_name,
            )
        )
        if cfg:
            cfg.last_test_status = "connected" if result.success else "failed"
            self.db.commit()
        return result

    def delete_credentials(self, user_id: UUID, provider_name: str) -> None:
        try:
            provider = SearchProviderFactory.get_provider(provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )
        cred = self.db.scalar(
            select(EncryptedProviderCredential).where(
                EncryptedProviderCredential.user_id == user_id,
                EncryptedProviderCredential.provider_type == "search",
                EncryptedProviderCredential.provider_name == provider.provider_name,
            )
        )
        if cred:
            self.db.delete(cred)
        cfg = self.db.scalar(
            select(SearchProviderConfig).where(
                SearchProviderConfig.user_id == user_id,
                SearchProviderConfig.provider_name == provider.provider_name,
            )
        )
        if cfg:
            cfg.last_test_status = "untested"
        self.db.commit()
