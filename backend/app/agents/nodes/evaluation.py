import time
from typing import List

from pydantic import BaseModel, Field

from app.agents.state import EvaluationReport, NoteState
from app.agents.utils import invoke_structured_or_json, strip_html
from app.providers.factory import ResolvedLLM


class EvaluationLLMOutput(BaseModel):
    passed: bool = True
    grammar_score: float = 0.9
    meaning_preservation_score: float = 0.95
    original_retention_score: float = 0.95
    issues: List[str] = Field(default_factory=list)
    feedback: str = ""


class EvaluationNode:
    """Evaluates grammar quality, meaning preservation, and original information retention."""

    def __init__(self, resolved_llm: ResolvedLLM):
        self.resolved_llm = resolved_llm

    async def __call__(self, state: NoteState) -> NoteState:
        started = time.perf_counter()
        orig_plain = strip_html(state.get("original_content", ""))
        enh_plain = strip_html(state.get("enhanced_content", ""))

        system_prompt = (
            "You are NotePilot's Quality Evaluation Agent. "
            "Compare the Original Note and Enhanced Note. "
            "Verify grammar quality, meaning preservation, and retention of all original facts. "
            "Set passed=false only if meaning was distorted or critical original points were dropped."
        )
        user_prompt = (
            f"Original Note:\n{orig_plain[:3500]}\n\n"
            f"Enhanced Note:\n{enh_plain[:3500]}"
        )

        try:
            res = await invoke_structured_or_json(
                self.resolved_llm.chat_model,
                self.resolved_llm.capabilities,
                EvaluationLLMOutput,
                system_prompt,
                user_prompt,
            )
            report = EvaluationReport(
                passed=res.passed and bool(enh_plain.strip()),
                grammar_score=max(0.0, min(1.0, res.grammar_score)),
                meaning_preservation_score=max(0.0, min(1.0, res.meaning_preservation_score)),
                original_retention_score=max(0.0, min(1.0, res.original_retention_score)),
                issues=res.issues,
                feedback=res.feedback,
            )
            status = "completed"
        except Exception as exc:
            # Deterministic baseline check if evaluator LLM call fails
            non_empty = bool(enh_plain.strip())
            report = EvaluationReport(
                passed=non_empty,
                grammar_score=0.85 if non_empty else 0.0,
                meaning_preservation_score=0.9 if non_empty else 0.0,
                original_retention_score=0.9 if non_empty else 0.0,
                issues=[] if non_empty else ["Enhanced content is empty."],
                feedback=f"Deterministic check used ({type(exc).__name__}).",
            )
            status = "fallback"

        duration_ms = int((time.perf_counter() - started) * 1000)
        steps = list(state.get("step_logs", []))
        steps.append(
            {
                "node_name": "EvaluationNode",
                "status": status,
                "tools_invoked": [],
                "output_summary": report.model_dump(),
                "duration_ms": duration_ms,
            }
        )
        return {
            "evaluation_results": report.model_dump(),
            "step_logs": steps,
        }
