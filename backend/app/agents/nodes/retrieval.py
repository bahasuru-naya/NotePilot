import time
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.agents.state import EnhancementPlan, NoteState


class RetrievalNode:
    """Retrieves semantically related user notes via pgvector + FTS hybrid search."""

    def __init__(self, db: Optional[Session]):
        self.db = db

    async def __call__(self, state: NoteState) -> NoteState:
        started = time.perf_counter()
        plan = EnhancementPlan.model_validate(state.get("enhancement_plan") or {})
        steps = list(state.get("step_logs", []))

        if not plan.run_related_notes or not self.db:
            steps.append(
                {
                    "node_name": "RetrievalNode",
                    "status": "skipped",
                    "tools_invoked": [],
                    "output_summary": {"reason": "disabled_or_no_session"},
                    "duration_ms": int((time.perf_counter() - started) * 1000),
                }
            )
            return {"related_notes": state.get("related_notes", []), "step_logs": steps}

        try:
            from app.services.knowledge_service import KnowledgeService

            related = await KnowledgeService(self.db).get_related_notes(
                note_id=UUID(state["note_id"]),
                user_id=UUID(state["user_id"]),
                limit=5,
            )
            payload = [r.model_dump(mode="json") for r in related]
            status = "completed"
        except Exception:
            payload = []
            status = "fallback"

        steps.append(
            {
                "node_name": "RetrievalNode",
                "status": status,
                "tools_invoked": ["hybrid_vector_fts_search"],
                "output_summary": {"related_count": len(payload)},
                "duration_ms": int((time.perf_counter() - started) * 1000),
            }
        )
        return {"related_notes": payload, "step_logs": steps}
