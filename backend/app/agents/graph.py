from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.nodes.approval import ApprovalNode
from app.agents.nodes.classification import ClassificationNode
from app.agents.nodes.enhancement import EnhancementNode
from app.agents.nodes.evaluation import EvaluationNode
from app.agents.nodes.planning import PlanningNode
from app.agents.nodes.retrieval import RetrievalNode
from app.agents.nodes.synthesis import SynthesisNode
from app.agents.nodes.web_research import WebResearchNode
from app.agents.state import EnhancementPlan, NoteState
from app.providers.factory import ResolvedLLM
from app.tools.search.factory import ResolvedSearchProvider
from sqlalchemy.orm import Session


def route_after_planning(state: NoteState) -> str:
    """Route to enhancement, web research, related note retrieval, or synthesis."""
    plan = EnhancementPlan.model_validate(state.get("enhancement_plan") or {})
    if any(
        [
            plan.run_grammar,
            plan.run_structure,
            plan.run_concepts,
            plan.run_extraction,
            plan.run_flashcards,
        ]
    ):
        return "enhance"
    if plan.run_web_research:
        return "web_research"
    if plan.run_related_notes:
        return "retrieval"
    return "synthesis"


def route_after_enhancement(state: NoteState) -> str:
    """Run WebResearchNode or RetrievalNode if planned."""
    plan = EnhancementPlan.model_validate(state.get("enhancement_plan") or {})
    if plan.run_web_research and not state.get("web_sources"):
        return "web_research"
    if plan.run_related_notes and not state.get("related_notes"):
        return "retrieval"
    return "synthesis"


def route_after_web_research(state: NoteState) -> str:
    """Run RetrievalNode after web research if planned."""
    plan = EnhancementPlan.model_validate(state.get("enhancement_plan") or {})
    if plan.run_related_notes and not state.get("related_notes"):
        return "retrieval"
    return "synthesis"


def route_after_evaluation(state: NoteState) -> str:
    """Route failed evaluations back to EnhancementNode up to max_iterations."""
    eval_report = state.get("evaluation_results") or {}
    passed = bool(eval_report.get("passed", True))
    iteration = int(state.get("iteration_count", 1))
    max_iterations = int(state.get("max_iterations", 2))

    if not passed and iteration < max_iterations:
        return "revise"
    return "approve"


def build_enhancement_graph(
    resolved_llm: ResolvedLLM,
    resolved_search: ResolvedSearchProvider | None = None,
    db: Session | None = None,
    checkpointer: MemorySaver | None = None,
):
    """
    Build and compile the NotePilot LangGraph enhancement workflow:
    START -> Classification -> Planning -> (Enhancement) -> (WebResearch)
          -> (Retrieval) -> Synthesis -> Evaluation -> (Revision or Approval) -> END
    """
    graph = StateGraph(NoteState)

    graph.add_node("classification", ClassificationNode(resolved_llm))
    graph.add_node("planning", PlanningNode())
    graph.add_node("enhancement", EnhancementNode(resolved_llm))
    graph.add_node("web_research", WebResearchNode(resolved_llm, resolved_search))
    graph.add_node("retrieval", RetrievalNode(db))
    graph.add_node("synthesis", SynthesisNode())
    graph.add_node("evaluation", EvaluationNode(resolved_llm))
    graph.add_node("approval", ApprovalNode())

    graph.add_edge(START, "classification")
    graph.add_edge("classification", "planning")
    graph.add_conditional_edges(
        "planning",
        route_after_planning,
        {
            "enhance": "enhancement",
            "web_research": "web_research",
            "retrieval": "retrieval",
            "synthesis": "synthesis",
        },
    )
    graph.add_conditional_edges(
        "enhancement",
        route_after_enhancement,
        {
            "web_research": "web_research",
            "retrieval": "retrieval",
            "synthesis": "synthesis",
        },
    )
    graph.add_conditional_edges(
        "web_research",
        route_after_web_research,
        {
            "retrieval": "retrieval",
            "synthesis": "synthesis",
        },
    )
    graph.add_edge("retrieval", "synthesis")
    graph.add_edge("synthesis", "evaluation")
    graph.add_conditional_edges(
        "evaluation",
        route_after_evaluation,
        {
            "revise": "enhancement",
            "approve": "approval",
        },
    )
    graph.add_edge("approval", END)

    return graph.compile(checkpointer=checkpointer or MemorySaver())
