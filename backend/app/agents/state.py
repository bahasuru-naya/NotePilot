from typing import Any, Dict, List, Literal, Optional, TypedDict
from pydantic import BaseModel, Field


NOTE_CATEGORIES = (
    "lecture",
    "technical",
    "research",
    "meeting",
    "personal",
    "project",
    "study",
    "general",
)


class EnhancementOptions(BaseModel):
    """User-configurable enhancement toggles."""

    grammar: bool = True
    structure: bool = True
    concepts: bool = True
    summary: bool = True
    extract_tasks_entities: bool = True
    generate_flashcards: bool = False
    web_research: bool = False
    related_notes: bool = False


class EnhancementPlan(BaseModel):
    """Conditional execution plan produced by PlanningNode."""

    run_grammar: bool = True
    run_structure: bool = True
    run_concepts: bool = False
    run_web_research: bool = False
    run_related_notes: bool = False
    run_extraction: bool = False
    run_flashcards: bool = False
    search_queries: List[str] = Field(default_factory=list)
    rationale: str = ""


class EvaluationReport(BaseModel):
    """Quality verification report produced by EvaluationNode."""

    passed: bool = True
    grammar_score: float = 1.0
    meaning_preservation_score: float = 1.0
    original_retention_score: float = 1.0
    issues: List[str] = Field(default_factory=list)
    feedback: str = ""


class NoteState(TypedDict, total=False):
    """Typed LangGraph state shared across all note enhancement nodes."""

    note_id: str
    user_id: str
    execution_id: str
    provider_name: str
    model_name: str

    title: str
    original_content: str
    current_content: str
    note_type: str
    detected_topics: List[str]

    enhancement_options: Dict[str, Any]
    enhancement_plan: Dict[str, Any]

    enhanced_content: str
    summary_short: str
    summary_detailed: str
    key_takeaways: List[str]
    concept_explanations: List[Dict[str, str]]
    external_additions: List[Dict[str, str]]

    extracted_entities: List[Dict[str, Any]]
    extracted_tasks: List[Dict[str, Any]]
    related_notes: List[Dict[str, Any]]
    web_sources: List[Dict[str, Any]]
    generated_flashcards: List[Dict[str, Any]]
    generated_quizzes: List[Dict[str, Any]]

    evaluation_results: Dict[str, Any]
    iteration_count: int
    max_iterations: int
    approval_status: Literal["pending", "awaiting_approval", "approved", "rejected", "modified"]
    execution_errors: List[str]
    step_logs: List[Dict[str, Any]]
