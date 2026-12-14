from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, new_uuid
from app.database.types import GUID


class LLMProviderConfig(Base, TimestampMixin):
    """Per-user LLM provider configuration (non-secret parameters)."""

    __tablename__ = "llm_providers"
    __table_args__ = (
        UniqueConstraint("user_id", "provider_name", name="uq_user_llm_provider"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider_name: Mapped[str] = mapped_column(String(50), nullable=False)
    selected_model: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    temperature: Mapped[float] = mapped_column(Float, default=0.3, nullable=False)
    max_tokens: Mapped[int] = mapped_column(Integer, default=2048, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_test_status: Mapped[str] = mapped_column(
        String(30), default="untested", nullable=False
    )
    last_tested_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    credential: Mapped[Optional["EncryptedProviderCredential"]] = relationship(
        back_populates="llm_provider", uselist=False, cascade="all, delete-orphan"
    )


class EncryptedProviderCredential(Base, TimestampMixin):
    """AES-256-GCM encrypted API keys isolated from plaintext config tables."""

    __tablename__ = "encrypted_provider_credentials"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "provider_type", "provider_name", name="uq_user_encrypted_cred"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    llm_provider_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(),
        ForeignKey("llm_providers.id", ondelete="CASCADE"),
        unique=True,
        nullable=True,
    )
    provider_type: Mapped[str] = mapped_column(String(30), nullable=False)  # llm | search | embedding
    provider_name: Mapped[str] = mapped_column(String(50), nullable=False)
    encrypted_api_key: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    nonce: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    masked_hint: Mapped[str] = mapped_column(String(32), nullable=False)
    key_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    llm_provider: Mapped[Optional["LLMProviderConfig"]] = relationship(
        back_populates="credential"
    )


class SearchProviderConfig(Base, TimestampMixin):
    """Per-user Web Search provider configuration."""

    __tablename__ = "search_provider_configs"
    __table_args__ = (
        UniqueConstraint("user_id", "provider_name", name="uq_user_search_provider"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider_name: Mapped[str] = mapped_column(String(50), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_search_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    max_results: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    search_trigger_mode: Mapped[str] = mapped_column(
        String(30), default="auto", nullable=False
    )
    last_test_status: Mapped[str] = mapped_column(
        String(30), default="untested", nullable=False
    )
