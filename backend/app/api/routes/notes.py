from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.note import (
    CategoryCreateRequest,
    CategoryResponse,
    DashboardSummaryResponse,
    NoteCreateRequest,
    NoteListResponse,
    NoteResponse,
    NoteUpdateRequest,
    NoteVersionResponse,
)
from app.services.import_service import extract_document_content
from app.services.knowledge_service import KnowledgeService
from app.services.note_service import NoteService

router = APIRouter(prefix="/api/notes", tags=["notes"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve dashboard metrics and recent notes for the authenticated user."""
    return NoteService(db).get_dashboard_summary(current_user.id)


@router.get("/categories", response_model=List[CategoryResponse])
def list_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List note categories owned by the current user."""
    categories = NoteService(db).list_categories(current_user.id)
    return [CategoryResponse.model_validate(c) for c in categories]


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    payload: CategoryCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a custom note category for the current user."""
    category = NoteService(db).create_category(current_user.id, payload)
    return CategoryResponse.model_validate(category)


@router.get("", response_model=NoteListResponse)
def list_notes(
    search: Optional[str] = Query(default=None, max_length=200),
    category_id: Optional[UUID] = Query(default=None),
    tag: Optional[str] = Query(default=None, max_length=64),
    favorite_only: bool = Query(default=False),
    archived: bool = Query(default=False),
    sort_by: str = Query(default="updated_at", pattern="^(updated_at|created_at|title)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List, search, and filter notes belonging to the authenticated user."""
    return NoteService(db).list_notes(
        user_id=current_user.id,
        search=search,
        category_id=category_id,
        tag=tag,
        favorite_only=favorite_only,
        archived=archived,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
async def create_note(
    payload: NoteCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new note, record immutable version 1, and index chunks/embeddings."""
    service = NoteService(db)
    created = service.create_note(current_user.id, payload)
    note_obj = service.repo.get_by_id(created.id, current_user.id)
    if note_obj:
        await KnowledgeService(db).index_note(note_obj)
        db.commit()
    return created


@router.post("/import", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
async def import_document_note(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Import a PDF, DOCX, TXT, or Markdown document as a new indexed note."""
    title, html_content = await extract_document_content(file)
    service = NoteService(db)
    created = service.create_note(
        current_user.id,
        NoteCreateRequest(
            title=title,
            content=html_content,
            note_type="research",
            tags=["imported"],
        ),
    )
    note_obj = service.repo.get_by_id(created.id, current_user.id)
    if note_obj:
        await KnowledgeService(db).index_note(note_obj)
        db.commit()
    return created


@router.get("/{note_id}", response_model=NoteResponse)
def get_note(
    note_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a single note owned by the current user."""
    return NoteService(db).get_note(note_id, current_user.id)


@router.put("/{note_id}", response_model=NoteResponse)
async def update_note(
    note_id: UUID,
    payload: NoteUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update note content/metadata while preserving original_content and re-indexing."""
    service = NoteService(db)
    updated = service.update_note(note_id, current_user.id, payload)
    if payload.content is not None or payload.title is not None:
        note_obj = service.repo.get_by_id(updated.id, current_user.id)
        if note_obj:
            await KnowledgeService(db).index_note(note_obj)
            db.commit()
    return updated


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    note_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a user-owned note."""
    NoteService(db).delete_note(note_id, current_user.id)


@router.get("/{note_id}/versions", response_model=List[NoteVersionResponse])
def get_note_versions(
    note_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List immutable version history for a note."""
    return NoteService(db).get_versions(note_id, current_user.id)


@router.post(
    "/{note_id}/versions/{version_id}/restore",
    response_model=NoteResponse,
)
def restore_note_version(
    note_id: UUID,
    version_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Restore a note's active content to a historical version snapshot."""
    return NoteService(db).restore_version(note_id, version_id, current_user.id)
