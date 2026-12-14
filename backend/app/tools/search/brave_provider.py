import time
from typing import List, Optional

import httpx

from app.tools.search.base import SearchConnectionResult, SearchProvider, SearchResult


class BraveSearchProvider(SearchProvider):
    """Brave Search API provider."""

    provider_name = "brave"
    display_name = "Brave Search"

    async def search(
        self, query: str, max_results: int, api_key: str
    ) -> List[SearchResult]:
        if not api_key:
            raise ValueError("Brave Search API key is required.")
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://api.search.brave.com/res/v1/web/search",
                params={"q": query, "count": max(1, min(max_results, 10))},
                headers={
                    "Accept": "application/json",
                    "X-Subscription-Token": api_key,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        results: List[SearchResult] = []
        for item in data.get("web", {}).get("results", []):
            url = (item.get("url") or "").strip()
            if not url:
                continue
            results.append(
                SearchResult(
                    title=(item.get("title") or url).strip(),
                    url=url,
                    snippet=(item.get("description") or "").strip(),
                    published_at=item.get("page_age"),
                    provider_name=self.provider_name,
                )
            )
        return results[:max_results]

    async def test_connection(self, api_key: Optional[str]) -> SearchConnectionResult:
        if not api_key:
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message="API key is not configured for Brave Search.",
            )
        started = time.perf_counter()
        try:
            await self.search("NotePilot test", max_results=1, api_key=api_key)
            return SearchConnectionResult(
                success=True,
                provider_name=self.provider_name,
                message="Connected to Brave Search successfully.",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        except httpx.HTTPStatusError as exc:
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message=f"Brave Search authentication failed (HTTP {exc.response.status_code}).",
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        except httpx.HTTPError:
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message="Unable to reach Brave Search API.",
            )
