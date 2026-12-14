import json
import time
import uuid
from collections.abc import AsyncGenerator
from typing import Any, Dict, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.agents.graph import build_enhancement_graph
from app.agents.nodes.persistence import PersistenceNode
from app.agents.state import NoteState
from app.models.agent import AgentExecution, AgentExecutionStep
from app.models.note import Note
from app.providers.factory import LLMFactory
from app.repositories.note_repository import NoteRepository
from app.services.knowledge_service import KnowledgeService
from app.tools.search.factory import SearchProviderFactory
from app.schemas.enhancement import (
    AgentStepResponse,
    ApproveEnhancementRequest,
    EnhancementOptionsRequest,
    EnhancementStatusResponse,
    RejectEnhancementRequest,
)
from app.schemas.note import NoteResponse


class EnhancementService:
    """Orchestrates LangGraph note enhancement, observability, and HITL approval."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = NoteRepository(db)

    def _get_owned_note(self, note_id: UUID, user_id: UUID) -> Note:
        note = self.repo.get_by_id(note_id, user_id)
        if not note:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Note not found."
            )
        return note

    def _prepare_run(
        self,
        note: Note,
        user_id: UUID,
        options: EnhancementOptionsRequest,
    ):
        try:
            resolved_llm = LLMFactory.resolve_for_user(
                self.db, user_id, provider_override=options.provider_override
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            )

        execution = AgentExecution(
            id=uuid.uuid4(),
            user_id=user_id,
            note_id=note.id,
            workflow_name="note_enhancement",
            status="running",
            llm_provider=resolved_llm.provider_name,
            model_name=resolved_llm.model,
        )
        self.db.add(execution)
        note.enhancement_status = "running"
        self.db.commit()

        resolved_search = SearchProviderFactory.resolve_for_user(self.db, user_id)
        effective_options = options.model_dump(
            exclude={"max_iterations", "provider_override"}
        )
        if (
            not effective_options.get("web_research")
            and resolved_search
            and resolved_search.auto_search_enabled
            and resolved_search.search_trigger_mode != "manual"
        ):
            effective_options["web_research"] = True

        initial_state: NoteState = {
            "note_id": str(note.id),
            "user_id": str(user_id),
            "execution_id": str(execution.id),
            "provider_name": resolved_llm.provider_name,
            "model_name": resolved_llm.model,
            "title": note.title,
            "original_content": note.original_content,
            "current_content": note.current_content,
            "note_type": note.note_type,
            "detected_topics": [],
            "enhancement_options": effective_options,
            "iteration_count": 0,
            "max_iterations": options.max_iterations,
            "approval_status": "pending",
            "execution_errors": [],
            "step_logs": [],
        }

        graph = build_enhancement_graph(
            resolved_llm, resolved_search=resolved_search, db=self.db
        )
        config = {"configurable": {"thread_id": str(execution.id)}}
        return execution, initial_state, graph, config

    def _finalize_run(
        self,
        note: Note,
        execution: AgentExecution,
        final_state: Dict[str, Any],
        elapsed_ms: int,
    ) -> EnhancementStatusResponse:
        step_logs = final_state.get("step_logs") or []
        for step in step_logs:
            self.db.add(
                AgentExecutionStep(
                    execution_id=execution.id,
                    node_name=step["node_name"],
                    status=step["status"],
                    tools_invoked=step.get("tools_invoked", []),
                    output_summary=step.get("output_summary", {}),
                    duration_ms=int(step.get("duration_ms", 0)),
                )
            )

        errors = final_state.get("execution_errors") or []
        execution.status = "awaiting_approval"
        execution.iteration_count = int(final_state.get("iteration_count", 0))
        execution.duration_ms = elapsed_ms
        execution.error_summary = {"errors": errors}

        enhanced_content = final_state.get("enhanced_content")
        note.enhanced_content = enhanced_content
        note.note_type = final_state.get("note_type", note.note_type)
        note.enhancement_status = "awaiting_approval"

        pending_payload = {
            "execution_id": str(execution.id),
            "note_type": note.note_type,
            "detected_topics": final_state.get("detected_topics", []),
            "enhanced_content": enhanced_content,
            "summary_short": final_state.get("summary_short", ""),
            "summary_detailed": final_state.get("summary_detailed", ""),
            "key_takeaways": final_state.get("key_takeaways", []),
            "concept_explanations": final_state.get("concept_explanations", []),
            "extracted_entities": final_state.get("extracted_entities", []),
            "extracted_tasks": final_state.get("extracted_tasks", []),
            "generated_flashcards": final_state.get("generated_flashcards", []),
            "web_sources": final_state.get("web_sources", []),
            "external_additions": final_state.get("external_additions", []),
            "related_notes": final_state.get("related_notes", []),
            "evaluation_results": final_state.get("evaluation_results", {}),
        }
        metadata = dict(note.extra_metadata or {})
        metadata["pending_enhancement"] = pending_payload
        note.extra_metadata = metadata

        self.db.commit()
        return self.get_status(note.id, note.user_id)

    async def run_enhancement(
        self,
        note_id: UUID,
        user_id: UUID,
        options: EnhancementOptionsRequest,
    ) -> EnhancementStatusResponse:
        note = self._get_owned_note(note_id, user_id)
        execution, initial_state, graph, config = self._prepare_run(
            note, user_id, options
        )
        started = time.perf_counter()
        final_state = await graph.ainvoke(initial_state, config=config)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return self._finalize_run(note, execution, final_state, elapsed_ms)

    async def stream_enhancement(
        self,
        note_id: UUID,
        user_id: UUID,
        options: EnhancementOptionsRequest,
    ) -> AsyncGenerator[str, None]:
        note = self._get_owned_note(note_id, user_id)
        execution, initial_state, graph, config = self._prepare_run(
            note, user_id, options
        )
        started = time.perf_counter()
        merged_state: Dict[str, Any] = dict(initial_state)

        try:
            async for chunk in graph.astream(
                initial_state, config=config, stream_mode="updates"
            ):
                for node_name, update in chunk.items():
                    if isinstance(update, dict):
                        merged_state.update(update)
                    event = {
                        "type": "node_update",
                        "node": node_name,
                        "execution_id": str(execution.id),
                        "iteration_count": merged_state.get("iteration_count", 0),
                    }
                    yield f"data: {json.dumps(event)}\n\n"

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            status_resp = self._finalize_run(
                note, execution, merged_state, elapsed_ms
            )
            done_event = {
                "type": "completed",
                "status": status_resp.model_dump(mode="json"),
            }
            yield f"data: {json.dumps(done_event)}\n\n"
        except Exception as exc:
            execution.status = "failed"
            execution.error_summary = {"errors": [type(exc).__name__]}
            note.enhancement_status = "failed"
            self.db.commit()
            yield f"data: {json.dumps({'type': 'error', 'message': 'Enhancement workflow failed.'})}\n\n"

    def get_status(self, note_id: UUID, user_id: UUID) -> EnhancementStatusResponse:
        note = self._get_owned_note(note_id, user_id)
        execution = self.db.scalar(
            select(AgentExecution)
            .options(selectinload(AgentExecution.steps))
            .where(
                AgentExecution.note_id == note_id,
                AgentExecution.user_id == user_id,
            )
            .order_by(desc(AgentExecution.created_at))
        )

        pending = (note.extra_metadata or {}).get("pending_enhancement") or {}
        return EnhancementStatusResponse(
            execution_id=execution.id if execution else None,
            note_id=note.id,
            status=note.enhancement_status,
            llm_provider=execution.llm_provider if execution else None,
            model_name=execution.model_name if execution else None,
            iteration_count=execution.iteration_count if execution else 0,
            duration_ms=execution.duration_ms if execution else 0,
            note_type=pending.get("note_type", note.note_type),
            detected_topics=pending.get("detected_topics", []),
            enhanced_content=pending.get("enhanced_content", note.enhanced_content),
            summary_short=pending.get("summary_short", ""),
            summary_detailed=pending.get("summary_detailed", ""),
            key_takeaways=pending.get("key_takeaways", []),
            concept_explanations=pending.get("concept_explanations", []),
            extracted_entities=pending.get("extracted_entities", []),
            extracted_tasks=pending.get("extracted_tasks", []),
            generated_flashcards=pending.get("generated_flashcards", []),
            web_sources=pending.get("web_sources", []),
            external_additions=pending.get("external_additions", []),
            related_notes=pending.get("related_notes", []),
            evaluation_results=pending.get("evaluation_results", {}),
            steps=(
                [AgentStepResponse.model_validate(s) for s in execution.steps]
                if execution
                else []
            ),
            updated_at=execution.updated_at if execution else note.updated_at,
        )

    def approve(
        self,
        note_id: UUID,
        user_id: UUID,
        payload: ApproveEnhancementRequest,
    ) -> NoteResponse:
        note = self._get_owned_note(note_id, user_id)
        pending = (note.extra_metadata or {}).get("pending_enhancement") or {}
        candidate = (
            payload.custom_content
            if payload.mode == "custom_edit" and payload.custom_content is not None
            else (pending.get("enhanced_content") or note.enhanced_content)
        )
        if not candidate:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No enhanced content is awaiting approval.",
            )

        exec_id_str = pending.get("execution_id")
        exec_id = UUID(exec_id_str) if exec_id_str else None
        if exec_id:
            execution = self.db.scalar(
                select(AgentExecution).where(
                    AgentExecution.id == exec_id,
                    AgentExecution.user_id == user_id,
                )
            )
            if execution:
                execution.status = "approved"

        PersistenceNode(self.db).apply_approval(
            note=note,
            user_id=user_id,
            approved_content=candidate,
            summary=pending.get("summary_short") or "AI-enhanced note",
            execution_id=exec_id,
            entities=pending.get("extracted_entities") if payload.apply_entities else [],
            tasks=pending.get("extracted_tasks") if payload.apply_tasks else [],
            flashcards=pending.get("generated_flashcards") if payload.apply_flashcards else [],
        )

        metadata = dict(note.extra_metadata or {})
        metadata["last_enhancement_summary"] = {
            "summary_short": pending.get("summary_short", ""),
            "summary_detailed": pending.get("summary_detailed", ""),
            "key_takeaways": pending.get("key_takeaways", []),
            "detected_topics": pending.get("detected_topics", []),
            "evaluation_results": pending.get("evaluation_results", {}),
        }
        metadata.pop("pending_enhancement", None)
        note.extra_metadata = metadata

        self.db.commit()
        refreshed = self.repo.get_by_id(note.id, user_id)
        return NoteResponse.model_validate(refreshed)

    def reject(
        self,
        note_id: UUID,
        user_id: UUID,
        payload: Optional[RejectEnhancementRequest] = None,
    ) -> NoteResponse:
        note = self._get_owned_note(note_id, user_id)
        metadata = dict(note.extra_metadata or {})
        pending = metadata.pop("pending_enhancement", None)
        note.extra_metadata = metadata
        note.enhancement_status = "rejected"

        if pending and pending.get("execution_id"):
            execution = self.db.scalar(
                select(AgentExecution).where(
                    AgentExecution.id == UUID(pending["execution_id"]),
                    AgentExecution.user_id == user_id,
                )
            )
            if execution:
                execution.status = "rejected"
                if payload and payload.reason:
                    execution.error_summary = {
                        **(execution.error_summary or {}),
                        "rejection_reason": payload.reason,
                    }

        self.db.commit()
        refreshed = self.repo.get_by_id(note.id, user_id)
        return NoteResponse.model_validate(refreshed)
