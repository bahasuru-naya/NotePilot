from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.knowledge import (
    EmbeddingProviderSummary,
    EmbeddingProviderUpdateRequest,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    ReindexResponse,
    RelatedNoteItem,
)
from app.services.knowledge_service import KnowledgeService

router = APIRouter(tags=["knowledge"])


@router.post("/api/knowledge/search", response_model=KnowledgeSearchResponse)
async def semantic_knowledge_search(
    payload: KnowledgeSearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Search the authenticated user's notes using hybrid vector + full-text retrieval."""
    return await KnowledgeService(db).hybrid_search(
        user_id=current_user.id, query=payload.query, limit=payload.limit
    )


@router.post("/api/knowledge/reindex", response_model=ReindexResponse)
async def reindex_knowledge_base(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Re-chunk and re-embed all active notes for the current user."""
    return await KnowledgeService(db).reindex_all_notes(current_user.id)


@router.get("/api/notes/{note_id}/related", response_model=List[RelatedNoteItem])
async def get_related_notes(
    note_id: UUID,
    limit: int = 5,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Find semantically related notes owned by the current user."""
    return await KnowledgeService(db).get_related_notes(
        note_id=note_id, user_id=current_user.id, limit=max(1, min(limit, 15))
    )


@router.get(
    "/api/settings/embedding-providers",
    response_model=List[EmbeddingProviderSummary],
)
def list_embedding_providers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List supported embedding providers and active configuration."""
    return KnowledgeService(db).list_embedding_providers(current_user.id)


@router.post(
    "/api/settings/embedding-providers",
    response_model=List[EmbeddingProviderSummary],
)
def update_embedding_provider(
    payload: EmbeddingProviderUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Configure active embedding provider, model, and encrypted API key."""
    return KnowledgeService(db).update_embedding_provider(current_user.id, payload)
