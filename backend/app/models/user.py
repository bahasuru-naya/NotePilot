from __future__ import annotations

import uuid
from typing import Any, Dict

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, new_uuid
from app.database.types import GUID, JSONType


class User(Base, TimestampMixin):
    """Registered NotePilot user account."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="user", nullable=False)

    settings: Mapped["UserSettings"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    notes: Mapped[list["Note"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserSettings(Base, TimestampMixin):
    """Per-user preferences and default provider selections."""

    __tablename__ = "user_settings"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    theme: Mapped[str] = mapped_column(String(20), default="system", nullable=False)
    default_llm_provider: Mapped[str] = mapped_column(
        String(50), default="groq", nullable=False
    )
    default_embedding_provider: Mapped[str] = mapped_column(
        String(50), default="openai", nullable=False
    )
    default_embedding_model: Mapped[str] = mapped_column(
        String(120), default="text-embedding-3-small", nullable=False
    )
    auto_enhance_on_import: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    auto_web_research: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    preferences: Mapped[Dict[str, Any]] = mapped_column(
        JSONType(), default=dict, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="settings")
