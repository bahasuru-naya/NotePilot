from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.enhancement import (
    ApproveEnhancementRequest,
    EnhancementOptionsRequest,
    EnhancementStatusResponse,
    RejectEnhancementRequest,
)
from app.schemas.note import NoteResponse
from app.services.enhancement_service import EnhancementService
from app.services.knowledge_service import KnowledgeService

router = APIRouter(prefix="/api/notes", tags=["enhancement"])


@router.post("/{note_id}/enhance")
async def enhance_note(
    note_id: UUID,
    stream: bool = Query(default=False),
    payload: Optional[EnhancementOptionsRequest] = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Trigger the LangGraph note enhancement workflow (JSON or SSE stream)."""
    options = payload or EnhancementOptionsRequest()
    service = EnhancementService(db)
    if stream:
        return StreamingResponse(
            service.stream_enhancement(note_id, current_user.id, options),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )
    return await service.run_enhancement(note_id, current_user.id, options)


@router.get("/{note_id}/enhancement-status", response_model=EnhancementStatusResponse)
def get_enhancement_status(
    note_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Inspect current/latest enhancement workflow results and execution steps."""
    return EnhancementService(db).get_status(note_id, current_user.id)


@router.post("/{note_id}/approve", response_model=NoteResponse)
async def approve_enhancement(
    note_id: UUID,
    payload: Optional[ApproveEnhancementRequest] = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve all, selected, or edited AI enhancement content into active note version."""
    service = EnhancementService(db)
    approved = service.approve(
        note_id, current_user.id, payload or ApproveEnhancementRequest()
    )
    note_obj = service.repo.get_by_id(note_id, current_user.id)
    if note_obj:
        await KnowledgeService(db).index_note(note_obj)
        db.commit()
    return approved


@router.post("/{note_id}/reject", response_model=NoteResponse)
def reject_enhancement(
    note_id: UUID,
    payload: Optional[RejectEnhancementRequest] = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Reject pending AI enhancement without modifying original or current note text."""
    return EnhancementService(db).reject(note_id, current_user.id, payload)
