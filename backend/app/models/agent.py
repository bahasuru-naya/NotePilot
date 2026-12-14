from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, new_uuid
from app.database.types import GUID, JSONType


class AgentExecution(Base, TimestampMixin):
    """Observability record for a LangGraph workflow execution."""

    __tablename__ = "agent_executions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    note_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("notes.id", ondelete="SET NULL"), index=True, nullable=True
    )
    workflow_name: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    llm_provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    iteration_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[Dict[str, Any]] = mapped_column(
        JSONType(), default=dict, nullable=False
    )

    steps: Mapped[List["AgentExecutionStep"]] = relationship(
        back_populates="execution", cascade="all, delete-orphan"
    )


class AgentExecutionStep(Base, TimestampMixin):
    """Granular node execution step inside an AgentExecution."""

    __tablename__ = "agent_execution_steps"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    execution_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("agent_executions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    node_name: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="completed", nullable=False)
    tools_invoked: Mapped[List[str]] = mapped_column(
        JSONType(), default=list, nullable=False
    )
    output_summary: Mapped[Dict[str, Any]] = mapped_column(
        JSONType(), default=dict, nullable=False
    )
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    execution: Mapped["AgentExecution"] = relationship(back_populates="steps")
