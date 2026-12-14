from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EnhancementOptionsRequest(BaseModel):
    grammar: bool = True
    structure: bool = True
    concepts: bool = True
    summary: bool = True
    extract_tasks_entities: bool = True
    generate_flashcards: bool = False
    web_research: bool = False
    related_notes: bool = False
    max_iterations: int = Field(default=2, ge=1, le=4)
    provider_override: Optional[str] = None


class AgentStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    node_name: str
    status: str
    tools_invoked: List[str]
    output_summary: Dict[str, Any]
    duration_ms: int


class EnhancementStatusResponse(BaseModel):
    execution_id: Optional[UUID] = None
    note_id: UUID
    status: str
    llm_provider: Optional[str] = None
    model_name: Optional[str] = None
    iteration_count: int = 0
    duration_ms: int = 0
    note_type: str = "general"
    detected_topics: List[str] = Field(default_factory=list)
    enhanced_content: Optional[str] = None
    summary_short: str = ""
    summary_detailed: str = ""
    key_takeaways: List[str] = Field(default_factory=list)
    concept_explanations: List[Dict[str, str]] = Field(default_factory=list)
    extracted_entities: List[Dict[str, Any]] = Field(default_factory=list)
    extracted_tasks: List[Dict[str, Any]] = Field(default_factory=list)
    generated_flashcards: List[Dict[str, Any]] = Field(default_factory=list)
    web_sources: List[Dict[str, Any]] = Field(default_factory=list)
    external_additions: List[Dict[str, str]] = Field(default_factory=list)
    related_notes: List[Dict[str, Any]] = Field(default_factory=list)
    evaluation_results: Dict[str, Any] = Field(default_factory=dict)
    steps: List[AgentStepResponse] = Field(default_factory=list)
    updated_at: Optional[datetime] = None


class ApproveEnhancementRequest(BaseModel):
    mode: Literal["accept_all", "accept_selected", "custom_edit"] = "accept_all"
    custom_content: Optional[str] = None
    apply_entities: bool = True
    apply_tasks: bool = True
    apply_flashcards: bool = True


class RejectEnhancementRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)
