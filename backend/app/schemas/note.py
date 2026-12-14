from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    color: str
    icon: str


class CategoryCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str = Field(default="#6366f1", max_length=30)
    icon: str = Field(default="folder", max_length=50)


class TagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class NoteVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_id: UUID
    version_number: int
    version_type: str
    title: str
    content: str
    summary: Optional[str] = None
    diff_metadata: Dict[str, Any]
    created_at: datetime


class NoteCreateRequest(BaseModel):
    title: str = Field(default="Untitled Note", min_length=1, max_length=255)
    content: str = Field(default="")
    note_type: str = Field(default="general", max_length=50)
    category_id: Optional[UUID] = None
    tags: List[str] = Field(default_factory=list)
    is_favorite: bool = False


class NoteUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    content: Optional[str] = None
    note_type: Optional[str] = Field(default=None, max_length=50)
    category_id: Optional[UUID] = None
    tags: Optional[List[str]] = None
    is_favorite: Optional[bool] = None
    is_archived: Optional[bool] = None
    save_version: bool = False


class NoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    category_id: Optional[UUID] = None
    category: Optional[CategoryResponse] = None
    title: str
    original_content: str
    current_content: str
    enhanced_content: Optional[str] = None
    note_type: str
    is_favorite: bool
    is_archived: bool
    enhancement_status: str
    extra_metadata: Dict[str, Any]
    tags: List[TagResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class NoteListResponse(BaseModel):
    items: List[NoteResponse]
    total: int


class DashboardSummaryResponse(BaseModel):
    total_notes: int
    favorite_notes: int
    recently_enhanced_count: int
    pending_tasks_count: int
    recent_notes: List[NoteResponse]
    recently_enhanced_notes: List[NoteResponse]
    default_llm_provider: str
    default_llm_model: str
