import time

from app.agents.state import NoteState


class ApprovalNode:
    """
    Human-in-the-Loop (HITL) gate.
    Never overwrites original or active note content without explicit user approval.
    """

    async def __call__(self, state: NoteState) -> NoteState:
        started = time.perf_counter()
        duration_ms = int((time.perf_counter() - started) * 1000)
        steps = list(state.get("step_logs", []))
        steps.append(
            {
                "node_name": "ApprovalNode",
                "status": "awaiting_approval",
                "tools_invoked": [],
                "output_summary": {"approval_status": "awaiting_approval"},
                "duration_ms": duration_ms,
            }
        )
        return {
            "approval_status": "awaiting_approval",
            "step_logs": steps,
        }
