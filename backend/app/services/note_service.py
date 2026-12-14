from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.knowledge import ExtractedTask
from app.models.note import Note, NoteCategory, NoteVersion
from app.models.provider import LLMProviderConfig
from app.repositories.note_repository import NoteRepository
from app.schemas.note import (
    CategoryCreateRequest,
    DashboardSummaryResponse,
    NoteCreateRequest,
    NoteListResponse,
    NoteResponse,
    NoteUpdateRequest,
    NoteVersionResponse,
)


class NoteService:
    """Domain service managing notes, immutable original content, and version history."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = NoteRepository(db)

    def list_notes(
        self,
        user_id: UUID,
        search: Optional[str] = None,
        category_id: Optional[UUID] = None,
        tag: Optional[str] = None,
        favorite_only: bool = False,
        archived: bool = False,
        sort_by: str = "updated_at",
        limit: int = 50,
        offset: int = 0,
    ) -> NoteListResponse:
        items, total = self.repo.list_notes(
            user_id=user_id,
            search=search,
            category_id=category_id,
            tag=tag,
            favorite_only=favorite_only,
            archived=archived,
            sort_by=sort_by,
            limit=limit,
            offset=offset,
        )
        return NoteListResponse(
            items=[NoteResponse.model_validate(n) for n in items],
            total=total,
        )

    def create_note(self, user_id: UUID, payload: NoteCreateRequest) -> NoteResponse:
        if payload.category_id:
            category = self.repo.get_category(payload.category_id, user_id)
            if not category:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Category not found.",
                )

        tags = self.repo.get_or_create_tags(user_id, payload.tags)
        note = Note(
            user_id=user_id,
            category_id=payload.category_id,
            title=payload.title.strip(),
            original_content=payload.content,
            current_content=payload.content,
            note_type=payload.note_type,
            is_favorite=payload.is_favorite,
            tags=tags,
        )
        self.repo.create(note)

        # Always record version 1 as the preserved original snapshot.
        v1 = NoteVersion(
            note_id=note.id,
            user_id=user_id,
            version_number=1,
            version_type="original",
            title=note.title,
            content=note.original_content,
            summary="Initial original note",
            diff_metadata={"source": "user_create"},
        )
        self.db.add(v1)
        self.db.commit()
        refreshed = self.repo.get_by_id(note.id, user_id)
        return NoteResponse.model_validate(refreshed)

    def get_note(self, note_id: UUID, user_id: UUID) -> NoteResponse:
        note = self.repo.get_by_id(note_id, user_id)
        if not note:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Note not found.",
            )
        return NoteResponse.model_validate(note)

    def update_note(
        self, note_id: UUID, user_id: UUID, payload: NoteUpdateRequest
    ) -> NoteResponse:
        note = self.repo.get_by_id(note_id, user_id)
        if not note:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Note not found.",
            )

        content_changed = False
        if payload.title is not None and payload.title.strip() != note.title:
            note.title = payload.title.strip()
            content_changed = True
        if payload.content is not None and payload.content != note.current_content:
            # Never overwrite note.original_content silently.
            note.current_content = payload.content
            content_changed = True
        if payload.note_type is not None:
            note.note_type = payload.note_type
        if payload.category_id is not None:
            category = self.repo.get_category(payload.category_id, user_id)
            if not category:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Category not found.",
                )
            note.category_id = payload.category_id
        if payload.tags is not None:
            note.tags = self.repo.get_or_create_tags(user_id, payload.tags)
        if payload.is_favorite is not None:
            note.is_favorite = payload.is_favorite
        if payload.is_archived is not None:
            note.is_archived = payload.is_archived

        if payload.save_version and content_changed:
            next_num = self.repo.get_next_version_number(note.id)
            self.db.add(
                NoteVersion(
                    note_id=note.id,
                    user_id=user_id,
                    version_number=next_num,
                    version_type="user_edit",
                    title=note.title,
                    content=note.current_content,
                    summary="Manual user edit snapshot",
                    diff_metadata={"source": "user_edit"},
                )
            )

        self.db.commit()
        refreshed = self.repo.get_by_id(note.id, user_id)
        return NoteResponse.model_validate(refreshed)

    def delete_note(self, note_id: UUID, user_id: UUID) -> None:
        note = self.repo.get_by_id(note_id, user_id)
        if not note:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Note not found.",
            )
        self.repo.delete(note)
        self.db.commit()

    def get_versions(self, note_id: UUID, user_id: UUID) -> List[NoteVersionResponse]:
        note = self.repo.get_by_id(note_id, user_id)
        if not note:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Note not found.",
            )
        versions = self.repo.get_versions(note_id, user_id)
        return [NoteVersionResponse.model_validate(v) for v in versions]

    def restore_version(
        self, note_id: UUID, version_id: UUID, user_id: UUID
    ) -> NoteResponse:
        note = self.repo.get_by_id(note_id, user_id)
        if not note:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Note not found.",
            )
        version = self.repo.get_version_by_id(note_id, version_id, user_id)
        if not version:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Version not found.",
            )

        note.title = version.title
        note.current_content = version.content
        next_num = self.repo.get_next_version_number(note.id)
        self.db.add(
            NoteVersion(
                note_id=note.id,
                user_id=user_id,
                version_number=next_num,
                version_type="user_edit",
                title=note.title,
                content=note.current_content,
                summary=f"Restored from version #{version.version_number}",
                diff_metadata={"restored_from_version_id": str(version.id)},
            )
        )
        self.db.commit()
        refreshed = self.repo.get_by_id(note.id, user_id)
        return NoteResponse.model_validate(refreshed)

    def list_categories(self, user_id: UUID) -> List[NoteCategory]:
        return self.repo.list_categories(user_id)

    def create_category(
        self, user_id: UUID, payload: CategoryCreateRequest
    ) -> NoteCategory:
        existing = self.db.scalar(
            select(NoteCategory).where(
                NoteCategory.user_id == user_id,
                NoteCategory.name == payload.name.strip(),
            )
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Category already exists.",
            )
        category = NoteCategory(
            user_id=user_id,
            name=payload.name.strip(),
            color=payload.color,
            icon=payload.icon,
        )
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        return category

    def get_dashboard_summary(self, user_id: UUID) -> DashboardSummaryResponse:
        total_notes = (
            self.db.scalar(
                select(func.count())
                .select_from(Note)
                .where(Note.user_id == user_id, Note.is_archived.is_(False))
            )
            or 0
        )
        favorite_notes = (
            self.db.scalar(
                select(func.count())
                .select_from(Note)
                .where(
                    Note.user_id == user_id,
                    Note.is_archived.is_(False),
                    Note.is_favorite.is_(True),
                )
            )
            or 0
        )
        recently_enhanced_notes, recently_enhanced_count = self.repo.list_notes(
            user_id=user_id,
            limit=5,
            offset=0,
        )
        enhanced_only = [n for n in recently_enhanced_notes if n.enhanced_content]
        recent_notes, _ = self.repo.list_notes(user_id=user_id, limit=6, offset=0)

        pending_tasks_count = (
            self.db.scalar(
                select(func.count())
                .select_from(ExtractedTask)
                .where(
                    ExtractedTask.user_id == user_id,
                    ExtractedTask.status != "completed",
                )
            )
            or 0
        )

        settings = get_settings()
        default_provider = self.db.scalar(
            select(LLMProviderConfig).where(
                LLMProviderConfig.user_id == user_id,
                LLMProviderConfig.is_default.is_(True),
            )
        )
        provider_name = (
            default_provider.provider_name
            if default_provider
            else settings.DEFAULT_LLM_PROVIDER
        )
        model_name = (
            default_provider.selected_model
            if default_provider
            else settings.DEFAULT_LLM_MODEL
        )

        return DashboardSummaryResponse(
            total_notes=total_notes,
            favorite_notes=favorite_notes,
            recently_enhanced_count=len(enhanced_only),
            pending_tasks_count=pending_tasks_count,
            recent_notes=[NoteResponse.model_validate(n) for n in recent_notes],
            recently_enhanced_notes=[
                NoteResponse.model_validate(n) for n in enhanced_only
            ],
            default_llm_provider=provider_name,
            default_llm_model=model_name,
        )
