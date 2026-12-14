import time
from typing import List

from pydantic import BaseModel, Field

from app.agents.state import NOTE_CATEGORIES, NoteState
from app.agents.utils import invoke_structured_or_json, strip_html
from app.providers.factory import ResolvedLLM


class ClassificationOutput(BaseModel):
    note_type: str = "general"
    detected_topics: List[str] = Field(default_factory=list)


class ClassificationNode:
    """Classifies the note category and detects core topics."""

    def __init__(self, resolved_llm: ResolvedLLM):
        self.resolved_llm = resolved_llm

    async def __call__(self, state: NoteState) -> NoteState:
        started = time.perf_counter()
        plain = strip_html(state.get("current_content") or state.get("original_content", ""))
        system_prompt = (
            "You are NotePilot's Note Classification Agent. "
            f"Classify the note into exactly one of: {', '.join(NOTE_CATEGORIES)}. "
            "Extract 1 to 5 concise topic keywords. Do not invent facts."
        )
        user_prompt = f"Title: {state.get('title', '')}\n\nNote Content:\n{plain[:4000]}"

        try:
            result = await invoke_structured_or_json(
                self.resolved_llm.chat_model,
                self.resolved_llm.capabilities,
                ClassificationOutput,
                system_prompt,
                user_prompt,
            )
            note_type = (
                result.note_type.lower().strip()
                if result.note_type.lower().strip() in NOTE_CATEGORIES
                else "general"
            )
            topics = [t.strip() for t in result.detected_topics if t.strip()][:6]
            status = "completed"
        except Exception as exc:
            note_type = state.get("note_type", "general")
            topics = []
            status = "fallback"
            errors = list(state.get("execution_errors", []))
            errors.append(f"ClassificationNode fallback: {type(exc).__name__}")
            state = {**state, "execution_errors": errors}

        duration_ms = int((time.perf_counter() - started) * 1000)
        steps = list(state.get("step_logs", []))
        steps.append(
            {
                "node_name": "ClassificationNode",
                "status": status,
                "tools_invoked": [],
                "output_summary": {
                    "note_type": note_type,
                    "detected_topics": topics,
                },
                "duration_ms": duration_ms,
            }
        )
        return {
            "note_type": note_type,
            "detected_topics": topics,
            "step_logs": steps,
            "execution_errors": state.get("execution_errors", []),
        }
