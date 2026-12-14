import time
from typing import List, Optional

import httpx

from app.tools.search.base import SearchConnectionResult, SearchProvider, SearchResult


class TavilySearchProvider(SearchProvider):
    """Tavily AI-optimized web search provider."""

    provider_name = "tavily"
    display_name = "Tavily Search"

    async def search(
        self, query: str, max_results: int, api_key: str
    ) -> List[SearchResult]:
        if not api_key:
            raise ValueError("Tavily API key is required.")
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "max_results": max(1, min(max_results, 10)),
                    "search_depth": "basic",
                    "include_answer": False,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        results: List[SearchResult] = []
        for item in data.get("results", []):
            url = (item.get("url") or "").strip()
            if not url:
                continue
            results.append(
                SearchResult(
                    title=(item.get("title") or url).strip(),
                    url=url,
                    snippet=(item.get("content") or "").strip(),
                    published_at=item.get("published_date"),
                    provider_name=self.provider_name,
                )
            )
        return results[:max_results]

    async def test_connection(self, api_key: Optional[str]) -> SearchConnectionResult:
        if not api_key:
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message="API key is not configured for Tavily.",
            )
        started = time.perf_counter()
        try:
            await self.search("NotePilot test", max_results=1, api_key=api_key)
            return SearchConnectionResult(
                success=True,
                provider_name=self.provider_name,
                message="Connected to Tavily Search successfully.",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        except httpx.HTTPStatusError as exc:
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message=f"Tavily authentication failed (HTTP {exc.response.status_code}).",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        except httpx.HTTPError:
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message="Unable to reach Tavily Search API.",
            )
