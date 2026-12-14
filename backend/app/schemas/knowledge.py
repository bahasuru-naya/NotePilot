from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.providers.embeddings.base import EmbeddingModelDescriptor


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=10, ge=1, le=50)


class KnowledgeSearchHit(BaseModel):
    note_id: UUID
    title: str
    note_type: str
    chunk_index: int
    snippet: str
    vector_score: float
    text_score: float
    combined_score: float
    updated_at: datetime


class KnowledgeSearchResponse(BaseModel):
    query: str
    provider_name: str
    model_name: str
    results: List[KnowledgeSearchHit]


class RelatedNoteItem(BaseModel):
    note_id: UUID
    title: str
    note_type: str
    similarity_score: float
    snippet: str


class ReindexResponse(BaseModel):
    indexed_notes: int
    indexed_chunks: int
    provider_name: str
    model_name: str


class EmbeddingProviderSummary(BaseModel):
    provider_name: str
    display_name: str
    requires_api_key: bool
    supports_base_url: bool
    is_default: bool
    selected_model: str
    base_url: Optional[str] = None
    has_api_key: bool
    masked_api_key: Optional[str] = None
    available_models: List[EmbeddingModelDescriptor]


class EmbeddingProviderUpdateRequest(BaseModel):
    provider_name: str = Field(min_length=1, max_length=50)
    selected_model: str = Field(min_length=1, max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=512)
    base_url: Optional[str] = Field(default=None, max_length=512)
