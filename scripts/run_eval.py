"""
NotePilot Multi-Provider Evaluation Harness.

Compares configured LLM providers across the reviewed evaluation dataset
in backend/tests/eval/evaluation_dataset.json.

Usage:
    python scripts/run_eval.py --providers groq openai
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.agents.graph import build_enhancement_graph  # noqa: E402
from app.agents.utils import strip_html  # noqa: E402
from app.providers.factory import LLMFactory  # noqa: E402


async def evaluate_provider(provider_name: str, api_key: str | None, model: str | None) -> dict:
    dataset_path = BACKEND_DIR / "tests" / "eval" / "evaluation_dataset.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    provider = LLMFactory.get_provider(provider_name)
    chosen_model = model or provider.default_model
    if provider.requires_api_key and not api_key:
        return {
            "provider": provider_name,
            "model": chosen_model,
            "status": "skipped_no_api_key",
        }

    from app.providers.factory import ResolvedLLM

    resolved = ResolvedLLM(
        provider_name=provider_name,
        model=chosen_model,
        chat_model=provider.get_chat_model(
            model=chosen_model, temperature=0.2, max_tokens=2048, api_key=api_key
        ),
        capabilities=provider.get_capabilities(chosen_model),
    )
    graph = build_enhancement_graph(resolved)

    results = []
    for case in dataset:
        if case["category"] == "retrieval_accuracy":
            continue
        out = await graph.ainvoke(
            {
                "note_id": case["id"],
                "user_id": "eval-user",
                "execution_id": f"eval-{case['id']}",
                "title": case["title"],
                "original_content": case["content"],
                "current_content": case["content"],
                "enhancement_options": case.get("options", {}),
                "iteration_count": 0,
                "max_iterations": 2,
                "step_logs": [],
                "execution_errors": [],
            },
            config={"configurable": {"thread_id": f"{provider_name}-{case['id']}"}},
        )
        plain_enh = strip_html(out.get("enhanced_content", "")).lower()
        retained = sum(
            1 for term in case.get("required_terms", []) if term.lower() in plain_enh
        )
        results.append(
            {
                "id": case["id"],
                "note_type": out.get("note_type"),
                "retention_ratio": retained / max(1, len(case.get("required_terms", []))),
                "evaluation": out.get("evaluation_results", {}),
            }
        )

    return {"provider": provider_name, "model": chosen_model, "cases": results}


def main():
    parser = argparse.ArgumentParser(description="Run NotePilot provider comparison evals")
    parser.add_argument("--providers", nargs="+", default=["groq"])
    args = parser.parse_args()
    for p in args.providers:
        res = asyncio.run(evaluate_provider(p, api_key=None, model=None))
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
