import time

from app.agents.state import EnhancementOptions, EnhancementPlan, NoteState
from app.agents.utils import strip_html


class PlanningNode:
    """
    Determines which enhancement branches should run based on note_type,
    note length, and user options so unnecessary work is skipped.
    """

    async def __call__(self, state: NoteState) -> NoteState:
        started = time.perf_counter()
        opts = EnhancementOptions.model_validate(state.get("enhancement_options") or {})
        note_type = state.get("note_type", "general")
        plain = strip_html(state.get("current_content") or state.get("original_content", ""))
        word_count = len(plain.split())

        is_simple_personal = note_type == "personal" and word_count < 35
        is_technical_or_study = note_type in {"lecture", "technical", "research", "study"}
        is_action_oriented = note_type in {"meeting", "project"}

        should_web_search = opts.web_research and not is_simple_personal
        queries = []
        if should_web_search:
            title = (state.get("title") or "").strip()
            topics = [t for t in (state.get("detected_topics") or []) if t]
            if title and topics:
                queries = [f"{title} {' '.join(topics[:2])}"]
            elif title:
                queries = [title]
            elif topics:
                queries = [" ".join(topics[:3])]

        plan = EnhancementPlan(
            run_grammar=opts.grammar,
            run_structure=opts.structure and word_count >= 12,
            run_concepts=opts.concepts and is_technical_or_study and not is_simple_personal,
            run_web_research=should_web_search,
            run_related_notes=opts.related_notes and word_count >= 15,
            run_extraction=(
                opts.extract_tasks_entities
                and (is_action_oriented or is_technical_or_study or word_count >= 30)
                and not is_simple_personal
            ),
            run_flashcards=opts.generate_flashcards and is_technical_or_study and not is_simple_personal,
            search_queries=queries,
            rationale=(
                "Skipped heavy enrichment for short personal note."
                if is_simple_personal
                else f"Planned targeted enhancements for '{note_type}' note ({word_count} words)."
            ),
        )

        duration_ms = int((time.perf_counter() - started) * 1000)
        steps = list(state.get("step_logs", []))
        steps.append(
            {
                "node_name": "PlanningNode",
                "status": "completed",
                "tools_invoked": [],
                "output_summary": plan.model_dump(),
                "duration_ms": duration_ms,
            }
        )
        return {
            "enhancement_plan": plan.model_dump(),
            "step_logs": steps,
        }
