import time
from typing import List, Optional

import httpx

from app.tools.search.base import SearchConnectionResult, SearchProvider, SearchResult


class SerpAPISearchProvider(SearchProvider):
    """SerpAPI Google search provider."""

    provider_name = "serpapi"
    display_name = "SerpAPI"

    async def search(
        self, query: str, max_results: int, api_key: str
    ) -> List[SearchResult]:
        if not api_key:
            raise ValueError("SerpAPI key is required.")
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://serpapi.com/search.json",
                params={
                    "engine": "google",
                    "q": query,
                    "num": max(1, min(max_results, 10)),
                    "api_key": api_key,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        results: List[SearchResult] = []
        for item in data.get("organic_results", []):
            url = (item.get("link") or "").strip()
            if not url:
                continue
            results.append(
                SearchResult(
                    title=(item.get("title") or url).strip(),
                    url=url,
                    snippet=(item.get("snippet") or "").strip(),
                    published_at=item.get("date"),
                    provider_name=self.provider_name,
                )
            )
        return results[:max_results]

    async def test_connection(self, api_key: Optional[str]) -> SearchConnectionResult:
        if not api_key:
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message="API key is not configured for SerpAPI.",
            )
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "https://serpapi.com/account.json",
                    params={"api_key": api_key},
                )
            latency_ms = int((time.perf_counter() - started) * 1000)
            if resp.status_code == 200:
                return SearchConnectionResult(
                    success=True,
                    provider_name=self.provider_name,
                    message="Connected to SerpAPI successfully.",
                    latency_ms=latency_ms,
                )
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message=f"SerpAPI authentication failed (HTTP {resp.status_code}).",
                latency_ms=latency_ms,
            )
        except httpx.HTTPError:
            return SearchConnectionResult(
                success=False,
                provider_name=self.provider_name,
                message="Unable to reach SerpAPI endpoint.",
            )
