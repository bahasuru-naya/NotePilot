from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, new_uuid
from app.database.types import GUID, JSONType

note_tag_links = Table(
    "note_tag_links",
    Base.metadata,
    Column(
        "note_id",
        GUID(),
        ForeignKey("notes.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tag_id",
        GUID(),
        ForeignKey("note_tags.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class NoteCategory(Base, TimestampMixin):
    """User-scoped note category."""

    __tablename__ = "note_categories"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_user_category_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str] = mapped_column(String(30), default="#6366f1", nullable=False)
    icon: Mapped[str] = mapped_column(String(50), default="folder", nullable=False)

    notes: Mapped[list["Note"]] = relationship(back_populates="category")


class NoteTag(Base, TimestampMixin):
    """User-scoped note tag."""

    __tablename__ = "note_tags"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_user_tag_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)

    notes: Mapped[list["Note"]] = relationship(
        secondary=note_tag_links, back_populates="tags"
    )


class Note(Base, TimestampMixin):
    """Core Note record preserving original_content alongside active & enhanced text."""

    __tablename__ = "notes"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(),
        ForeignKey("note_categories.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="Untitled Note")
    original_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    current_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    enhanced_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    note_type: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enhancement_status: Mapped[str] = mapped_column(
        String(40), default="idle", nullable=False
    )
    extra_metadata: Mapped[Dict[str, Any]] = mapped_column(
        "metadata", JSONType(), default=dict, nullable=False
    )

    user = relationship("User", back_populates="notes")
    category: Mapped[Optional["NoteCategory"]] = relationship(back_populates="notes")
    tags: Mapped[list["NoteTag"]] = relationship(
        secondary=note_tag_links, back_populates="notes"
    )
    versions: Mapped[list["NoteVersion"]] = relationship(
        back_populates="note",
        cascade="all, delete-orphan",
        order_by="NoteVersion.version_number.desc()",
    )


class NoteVersion(Base, TimestampMixin):
    """Immutable version snapshot of a note (original, user_edit, ai_enhanced)."""

    __tablename__ = "note_versions"
    __table_args__ = (
        UniqueConstraint("note_id", "version_number", name="uq_note_version_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    note_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("notes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    version_type: Mapped[str] = mapped_column(
        String(30), default="original", nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diff_metadata: Mapped[Dict[str, Any]] = mapped_column(
        JSONType(), default=dict, nullable=False
    )
    execution_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)

    note: Mapped["Note"] = relationship(back_populates="versions")


class NoteRelationship(Base, TimestampMixin):
    """Knowledge graph edge linking two user notes with confidence and evidence."""

    __tablename__ = "note_relationships"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_note_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("notes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_note_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("notes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    relationship_type: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, default="", nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(30), default="suggested", nullable=False
    )
