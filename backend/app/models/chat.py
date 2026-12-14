from __future__ import annotations

import uuid
from typing import Any, Dict, List

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, new_uuid
from app.database.types import GUID, JSONType


class ConversationThread(Base, TimestampMixin):
    """Personal knowledge AI chat thread."""

    __tablename__ = "conversation_threads"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), default="New Conversation", nullable=False)
    context_note_ids: Mapped[List[str]] = mapped_column(
        JSONType(), default=list, nullable=False
    )

    messages: Mapped[List["ConversationMessage"]] = relationship(
        back_populates="thread",
        cascade="all, delete-orphan",
        order_by="ConversationMessage.created_at.asc()",
    )


class ConversationMessage(Base, TimestampMixin):
    """Individual message in a ConversationThread with citations and tool logs."""

    __tablename__ = "conversation_messages"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    thread_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("conversation_threads.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONType(), default=list, nullable=False
    )
    tool_calls: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONType(), default=list, nullable=False
    )

    thread: Mapped["ConversationThread"] = relationship(back_populates="messages")
