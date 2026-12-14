from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.agent import AgentExecution
from app.models.user import User
from app.schemas.enhancement import AgentStepResponse
from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Any, Dict, Optional


class ExecutionObservabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_id: Optional[UUID] = None
    workflow_name: str
    status: str
    llm_provider: str
    model_name: str
    iteration_count: int
    total_tokens: int
    duration_ms: int
    error_summary: Dict[str, Any]
    created_at: datetime
    steps: List[AgentStepResponse] = []


router = APIRouter(prefix="/api/observability", tags=["observability"])


@router.get("/executions", response_model=List[ExecutionObservabilityResponse])
def list_agent_executions(
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return recent LangGraph execution traces and metrics for the current user."""
    rows = list(
        db.scalars(
            select(AgentExecution)
            .options(selectinload(AgentExecution.steps))
            .where(AgentExecution.user_id == current_user.id)
            .order_by(desc(AgentExecution.created_at))
            .limit(max(1, min(limit, 100)))
        ).all()
    )
    return [ExecutionObservabilityResponse.model_validate(r) for r in rows]
