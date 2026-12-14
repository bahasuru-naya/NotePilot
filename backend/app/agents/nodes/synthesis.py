import html
import time

from app.agents.state import NoteState


class SynthesisNode:
    """
    Assembles the final enhanced note candidate while keeping AI explanations
    clearly labeled and separated from original user content.
    """

    async def __call__(self, state: NoteState) -> NoteState:
        started = time.perf_counter()
        enhanced = state.get("enhanced_content") or state.get("current_content", "")
        explanations = state.get("concept_explanations") or []
        external_additions = state.get("external_additions") or []

        if explanations:
            items = "".join(
                f"<li><strong>{html.escape(c.get('term', 'Concept'))}:</strong> "
                f"{html.escape(c.get('explanation', ''))}</li>"
                for c in explanations
                if c.get("term") or c.get("explanation")
            )
            if items and "AI Concept Clarifications" not in enhanced:
                enhanced = (
                    f"{enhanced}"
                    f"<h3>AI Concept Clarifications</h3>"
                    f"<ul>{items}</ul>"
                )

        if external_additions:
            ext_items = "".join(
                f"<li>{html.escape(a.get('fact', ''))} "
                f"(<a href=\"{html.escape(a.get('source_url', ''), quote=True)}\" "
                f"target=\"_blank\" rel=\"noopener noreferrer\">"
                f"{html.escape(a.get('source_title') or a.get('source_url', 'Source'))}</a>"
                f"{(' · ' + html.escape(a['published_at'])) if a.get('published_at') else ''})</li>"
                for a in external_additions
                if a.get("fact") and a.get("source_url")
            )
            if ext_items and "External Web Research" not in enhanced:
                enhanced = (
                    f"{enhanced}"
                    f"<h3>External Web Research (Attributed Sources)</h3>"
                    f"<ul>{ext_items}</ul>"
                )

        duration_ms = int((time.perf_counter() - started) * 1000)
        steps = list(state.get("step_logs", []))
        steps.append(
            {
                "node_name": "SynthesisNode",
                "status": "completed",
                "tools_invoked": [],
                "output_summary": {
                    "has_explanations": bool(explanations),
                    "has_external_sources": bool(external_additions),
                    "has_summary": bool(state.get("summary_short")),
                },
                "duration_ms": duration_ms,
            }
        )
        return {
            "enhanced_content": enhanced,
            "step_logs": steps,
        }
