from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_secret, encrypt_secret
from app.models.provider import EncryptedProviderCredential, LLMProviderConfig
from app.models.user import UserSettings
from app.providers.base import ConnectionTestResult
from app.providers.factory import LLMFactory
from app.providers.ollama_provider import normalize_ollama_url
from app.schemas.provider import (
    LLMProviderSummary,
    LLMProviderTestRequest,
    LLMProviderUpdateRequest,
    LLMProviderUpsertRequest,
    SetDefaultProviderRequest,
)


class ProviderSettingsService:
    """Manages user-scoped LLM provider configs and AES-256-GCM encrypted credentials."""

    def __init__(self, db: Session):
        self.db = db

    def list_providers(self, user_id: UUID) -> List[LLMProviderSummary]:
        configs = {
            c.provider_name: c
            for c in self.db.scalars(
                select(LLMProviderConfig).where(LLMProviderConfig.user_id == user_id)
            ).all()
        }
        creds = {
            c.provider_name: c
            for c in self.db.scalars(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "llm",
                )
            ).all()
        }

        has_any_default = any(c.is_default for c in configs.values())
        summaries: List[LLMProviderSummary] = []

        for provider in LLMFactory.list_providers():
            cfg = configs.get(provider.provider_name)
            cred = creds.get(provider.provider_name)
            is_default = (
                cfg.is_default
                if cfg is not None
                else (not has_any_default and provider.provider_name == "groq")
            )
            summaries.append(
                LLMProviderSummary(
                    provider_name=provider.provider_name,
                    display_name=provider.display_name,
                    requires_api_key=provider.requires_api_key,
                    supports_base_url=provider.supports_base_url,
                    selected_model=(
                        cfg.selected_model if cfg else provider.default_model
                    ),
                    base_url=(
                        cfg.base_url if cfg else provider.default_base_url
                    ),
                    temperature=cfg.temperature if cfg else 0.3,
                    max_tokens=cfg.max_tokens if cfg else 2048,
                    is_default=is_default,
                    is_enabled=cfg.is_enabled if cfg else True,
                    has_api_key=cred is not None,
                    masked_api_key=cred.masked_hint if cred else None,
                    last_test_status=cfg.last_test_status if cfg else "untested",
                    last_tested_at=cfg.last_tested_at if cfg else None,
                    available_models=provider.list_models(),
                )
            )

        return summaries

    def upsert_provider(
        self, user_id: UUID, payload: LLMProviderUpsertRequest
    ) -> LLMProviderSummary:
        try:
            provider = LLMFactory.get_provider(payload.provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        base_url = payload.base_url
        if provider.supports_base_url:
            try:
                base_url = normalize_ollama_url(base_url)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
                )

        cfg = self.db.scalar(
            select(LLMProviderConfig).where(
                LLMProviderConfig.user_id == user_id,
                LLMProviderConfig.provider_name == provider.provider_name,
            )
        )
        if not cfg:
            cfg = LLMProviderConfig(
                user_id=user_id,
                provider_name=provider.provider_name,
                selected_model=payload.selected_model.strip(),
                base_url=base_url,
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
                is_default=payload.set_as_default,
            )
            self.db.add(cfg)
            self.db.flush()
        else:
            cfg.selected_model = payload.selected_model.strip()
            cfg.base_url = base_url
            cfg.temperature = payload.temperature
            cfg.max_tokens = payload.max_tokens

        if payload.api_key and payload.api_key.strip():
            self._store_encrypted_key(
                user_id=user_id,
                llm_provider_id=cfg.id,
                provider_name=provider.provider_name,
                raw_api_key=payload.api_key.strip(),
            )
            cfg.last_test_status = "untested"

        if payload.set_as_default:
            self._mark_default(user_id, provider.provider_name)

        self.db.commit()
        return self._get_summary(user_id, provider.provider_name)

    def update_provider(
        self,
        user_id: UUID,
        provider_name: str,
        payload: LLMProviderUpdateRequest,
    ) -> LLMProviderSummary:
        try:
            provider = LLMFactory.get_provider(provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        cfg = self.db.scalar(
            select(LLMProviderConfig).where(
                LLMProviderConfig.user_id == user_id,
                LLMProviderConfig.provider_name == provider.provider_name,
            )
        )
        if not cfg:
            cfg = LLMProviderConfig(
                user_id=user_id,
                provider_name=provider.provider_name,
                selected_model=payload.selected_model or provider.default_model,
                base_url=provider.default_base_url,
            )
            self.db.add(cfg)
            self.db.flush()

        if payload.selected_model is not None:
            cfg.selected_model = payload.selected_model.strip()
        if payload.temperature is not None:
            cfg.temperature = payload.temperature
        if payload.max_tokens is not None:
            cfg.max_tokens = payload.max_tokens
        if payload.base_url is not None and provider.supports_base_url:
            try:
                cfg.base_url = normalize_ollama_url(payload.base_url)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
                )
        if payload.api_key and payload.api_key.strip():
            self._store_encrypted_key(
                user_id=user_id,
                llm_provider_id=cfg.id,
                provider_name=provider.provider_name,
                raw_api_key=payload.api_key.strip(),
            )
            cfg.last_test_status = "untested"

        self.db.commit()
        return self._get_summary(user_id, provider.provider_name)

    def delete_credentials(self, user_id: UUID, provider_name: str) -> None:
        try:
            provider = LLMFactory.get_provider(provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        cred = self.db.scalar(
            select(EncryptedProviderCredential).where(
                EncryptedProviderCredential.user_id == user_id,
                EncryptedProviderCredential.provider_type == "llm",
                EncryptedProviderCredential.provider_name == provider.provider_name,
            )
        )
        if cred:
            self.db.delete(cred)

        cfg = self.db.scalar(
            select(LLMProviderConfig).where(
                LLMProviderConfig.user_id == user_id,
                LLMProviderConfig.provider_name == provider.provider_name,
            )
        )
        if cfg:
            cfg.last_test_status = "untested"
            cfg.last_tested_at = None

        self.db.commit()

    async def test_connection(
        self,
        user_id: UUID,
        provider_name: str,
        payload: Optional[LLMProviderTestRequest] = None,
    ) -> ConnectionTestResult:
        try:
            provider = LLMFactory.get_provider(provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        cfg = self.db.scalar(
            select(LLMProviderConfig).where(
                LLMProviderConfig.user_id == user_id,
                LLMProviderConfig.provider_name == provider.provider_name,
            )
        )

        api_key: Optional[str] = (
            payload.api_key.strip()
            if payload and payload.api_key and payload.api_key.strip()
            else None
        )
        if not api_key and provider.requires_api_key:
            cred = self.db.scalar(
                select(EncryptedProviderCredential).where(
                    EncryptedProviderCredential.user_id == user_id,
                    EncryptedProviderCredential.provider_type == "llm",
                    EncryptedProviderCredential.provider_name == provider.provider_name,
                )
            )
            if cred:
                api_key = decrypt_secret(cred.encrypted_api_key, cred.nonce)

        model = (
            (payload.model if payload and payload.model else None)
            or (cfg.selected_model if cfg else provider.default_model)
        )
        base_url = (
            (payload.base_url if payload and payload.base_url else None)
            or (cfg.base_url if cfg else provider.default_base_url)
        )

        result = await provider.test_connection(
            model=model, api_key=api_key, base_url=base_url
        )

        if cfg:
            cfg.last_test_status = "connected" if result.success else "failed"
            cfg.last_tested_at = datetime.now(timezone.utc)
            self.db.commit()

        return result

    def set_default(
        self, user_id: UUID, payload: SetDefaultProviderRequest
    ) -> LLMProviderSummary:
        try:
            provider = LLMFactory.get_provider(payload.provider_name)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        cfg = self.db.scalar(
            select(LLMProviderConfig).where(
                LLMProviderConfig.user_id == user_id,
                LLMProviderConfig.provider_name == provider.provider_name,
            )
        )
        if not cfg:
            cfg = LLMProviderConfig(
                user_id=user_id,
                provider_name=provider.provider_name,
                selected_model=payload.selected_model or provider.default_model,
                base_url=provider.default_base_url,
                is_default=True,
            )
            self.db.add(cfg)
            self.db.flush()
        elif payload.selected_model:
            cfg.selected_model = payload.selected_model.strip()

        self._mark_default(user_id, provider.provider_name)
        self.db.commit()
        return self._get_summary(user_id, provider.provider_name)

    def _mark_default(self, user_id: UUID, provider_name: str) -> None:
        all_cfgs = self.db.scalars(
            select(LLMProviderConfig).where(LLMProviderConfig.user_id == user_id)
        ).all()
        for item in all_cfgs:
            item.is_default = item.provider_name == provider_name

        settings = self.db.scalar(
            select(UserSettings).where(UserSettings.user_id == user_id)
        )
        if settings:
            settings.default_llm_provider = provider_name

    def _store_encrypted_key(
        self,
        user_id: UUID,
        llm_provider_id: UUID,
        provider_name: str,
        raw_api_key: str,
    ) -> None:
        ciphertext, nonce, masked_hint = encrypt_secret(raw_api_key)
        cred = self.db.scalar(
            select(EncryptedProviderCredential).where(
                EncryptedProviderCredential.user_id == user_id,
                EncryptedProviderCredential.provider_type == "llm",
                EncryptedProviderCredential.provider_name == provider_name,
            )
        )
        if not cred:
            cred = EncryptedProviderCredential(
                user_id=user_id,
                llm_provider_id=llm_provider_id,
                provider_type="llm",
                provider_name=provider_name,
                encrypted_api_key=ciphertext,
                nonce=nonce,
                masked_hint=masked_hint,
            )
            self.db.add(cred)
        else:
            cred.llm_provider_id = llm_provider_id
            cred.encrypted_api_key = ciphertext
            cred.nonce = nonce
            cred.masked_hint = masked_hint
            cred.key_version += 1

    def _get_summary(self, user_id: UUID, provider_name: str) -> LLMProviderSummary:
        for item in self.list_providers(user_id):
            if item.provider_name == provider_name:
                return item
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found."
        )
