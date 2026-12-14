from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.note import Note, NoteCategory, NoteTag, NoteVersion


class NoteRepository:
    """Data access layer for user-isolated Notes, Versions, Categories, and Tags."""

    def __init__(self, db: Session):
        self.db = db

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
    ) -> Tuple[List[Note], int]:
        filters = [Note.user_id == user_id, Note.is_archived == archived]

        if favorite_only:
            filters.append(Note.is_favorite.is_(True))
        if category_id is not None:
            filters.append(Note.category_id == category_id)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Note.title.ilike(pattern),
                    Note.current_content.ilike(pattern),
                    Note.original_content.ilike(pattern),
                )
            )
        if tag:
            filters.append(Note.tags.any(NoteTag.name == tag.strip().lower()))

        count_stmt = select(func.count()).select_from(Note).where(*filters)
        total = self.db.scalar(count_stmt) or 0

        order_col = Note.updated_at
        if sort_by == "created_at":
            order_col = Note.created_at
        elif sort_by == "title":
            order_col = Note.title

        stmt = (
            select(Note)
            .options(selectinload(Note.tags), selectinload(Note.category))
            .where(*filters)
            .order_by(desc(order_col) if sort_by != "title" else order_col.asc())
            .offset(offset)
            .limit(limit)
        )
        items = list(self.db.scalars(stmt).all())
        return items, total

    def get_by_id(self, note_id: UUID, user_id: UUID) -> Optional[Note]:
        stmt = (
            select(Note)
            .options(selectinload(Note.tags), selectinload(Note.category))
            .where(Note.id == note_id, Note.user_id == user_id)
        )
        return self.db.scalar(stmt)

    def create(self, note: Note) -> Note:
        self.db.add(note)
        self.db.flush()
        return note

    def delete(self, note: Note) -> None:
        self.db.delete(note)

    def get_versions(self, note_id: UUID, user_id: UUID) -> List[NoteVersion]:
        stmt = (
            select(NoteVersion)
            .where(NoteVersion.note_id == note_id, NoteVersion.user_id == user_id)
            .order_by(NoteVersion.version_number.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_version_by_id(
        self, note_id: UUID, version_id: UUID, user_id: UUID
    ) -> Optional[NoteVersion]:
        stmt = select(NoteVersion).where(
            NoteVersion.id == version_id,
            NoteVersion.note_id == note_id,
            NoteVersion.user_id == user_id,
        )
        return self.db.scalar(stmt)

    def get_next_version_number(self, note_id: UUID) -> int:
        stmt = select(func.max(NoteVersion.version_number)).where(
            NoteVersion.note_id == note_id
        )
        current_max = self.db.scalar(stmt) or 0
        return int(current_max) + 1

    def list_categories(self, user_id: UUID) -> List[NoteCategory]:
        stmt = (
            select(NoteCategory)
            .where(NoteCategory.user_id == user_id)
            .order_by(NoteCategory.name.asc())
        )
        return list(self.db.scalars(stmt).all())

    def get_category(self, category_id: UUID, user_id: UUID) -> Optional[NoteCategory]:
        stmt = select(NoteCategory).where(
            NoteCategory.id == category_id, NoteCategory.user_id == user_id
        )
        return self.db.scalar(stmt)

    def get_or_create_tags(self, user_id: UUID, tag_names: List[str]) -> List[NoteTag]:
        normalized = sorted({name.strip().lower() for name in tag_names if name.strip()})
        if not normalized:
            return []

        existing_stmt = select(NoteTag).where(
            NoteTag.user_id == user_id, NoteTag.name.in_(normalized)
        )
        existing = {tag.name: tag for tag in self.db.scalars(existing_stmt).all()}

        result: List[NoteTag] = []
        for name in normalized:
            if name in existing:
                result.append(existing[name])
            else:
                tag = NoteTag(user_id=user_id, name=name)
                self.db.add(tag)
                self.db.flush()
                result.append(tag)
        return result
