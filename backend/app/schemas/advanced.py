from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# --- Knowledge Graph ---
class GraphNodeItem(BaseModel):
    id: str
    note_id: UUID
    title: str
    note_type: str
    entities: List[str] = Field(default_factory=list)


class GraphEdgeItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_note_id: UUID
    target_note_id: UUID
    relationship_type: str
    confidence: float
    evidence: str
    approval_status: str


class KnowledgeGraphResponse(BaseModel):
    nodes: List[GraphNodeItem]
    edges: List[GraphEdgeItem]


class RelationshipUpdateRequest(BaseModel):
    approval_status: Optional[Literal["approved", "rejected", "suggested"]] = None
    relationship_type: Optional[str] = Field(default=None, max_length=50)
    evidence: Optional[str] = Field(default=None, max_length=1000)


# --- Tasks ---
class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    priority: Literal["low", "medium", "high"] = "medium"
    status: Literal["pending", "in_progress", "completed"] = "pending"
    due_date: Optional[datetime] = None
    assignee: Optional[str] = Field(default=None, max_length=120)
    note_id: Optional[UUID] = None


class TaskUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    priority: Optional[Literal["low", "medium", "high"]] = None
    status: Optional[Literal["pending", "in_progress", "completed"]] = None
    due_date: Optional[datetime] = None
    assignee: Optional[str] = Field(default=None, max_length=120)


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_id: Optional[UUID] = None
    title: str
    description: str
    priority: str
    status: str
    due_date: Optional[datetime] = None
    assignee: Optional[str] = None
    requires_approval: bool
    created_at: datetime
    updated_at: datetime


# --- Flashcards & Quizzes ---
class FlashcardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_id: UUID
    front: str
    back: str
    difficulty: str
    interval_days: int
    ease_factor: float
    next_review_at: Optional[datetime] = None


class FlashcardReviewRequest(BaseModel):
    quality: int = Field(ge=1, le=5)


class QuizQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    note_id: UUID
    question: str
    options: List[str]
    correct_answer: str
    explanation: str


class StudyGenerationResponse(BaseModel):
    flashcards_created: int
    quizzes_created: int


# --- Chat ---
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    thread_id: Optional[UUID] = None
    use_web_search: bool = False
    context_note_ids: List[UUID] = Field(default_factory=list)


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    thread_id: UUID
    role: str
    content: str
    citations: List[Dict[str, Any]]
    tool_calls: List[Dict[str, Any]]
    created_at: datetime


class ChatThreadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    context_note_ids: List[str]
    created_at: datetime
    updated_at: datetime


class ChatTurnResponse(BaseModel):
    thread: ChatThreadResponse
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse
