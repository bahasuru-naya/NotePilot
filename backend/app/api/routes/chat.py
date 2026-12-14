from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.chat import ConversationThread
from app.models.user import User
from app.schemas.advanced import (
    ChatMessageResponse,
    ChatRequest,
    ChatThreadResponse,
)
from app.services.chat_service import ChatService

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("")
async def chat_with_knowledge(
    payload: ChatRequest,
    stream: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Chat with Personal Knowledge Assistant (JSON or SSE stream)."""
    service = ChatService(db)
    if stream:
        return StreamingResponse(
            service.stream_chat(current_user.id, payload),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return await service.chat(current_user.id, payload)


@router.get("/threads", response_model=List[ChatThreadResponse])
def list_chat_threads(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List user's AI assistant conversation threads."""
    return ChatService(db).list_threads(current_user.id)


@router.get("/threads/{thread_id}/messages", response_model=List[ChatMessageResponse])
def get_thread_messages(
    thread_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fetch messages for a user-owned conversation thread."""
    return ChatService(db).get_messages(thread_id, current_user.id)


@router.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_thread(
    thread_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a user-owned conversation thread."""
    thread = db.scalar(
        select(ConversationThread).where(
            ConversationThread.id == thread_id,
            ConversationThread.user_id == current_user.id,
        )
    )
    if not thread:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Thread not found."
        )
    db.delete(thread)
    db.commit()
