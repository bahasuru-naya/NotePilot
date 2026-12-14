from abc import ABC, abstractmethod
from typing import List, Optional

from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    """Normalized web search result returned by any SearchProvider."""

    title: str
    url: str
    snippet: str = ""
    published_at: Optional[str] = None
    provider_name: str


class SearchConnectionResult(BaseModel):
    """Result of testing a web search provider's API key."""

    success: bool
    provider_name: str
    message: str
    latency_ms: int = 0


class SearchProvider(ABC):
    """Abstract interface for web search integrations."""

    provider_name: str
    display_name: str

    @abstractmethod
    async def search(
        self, query: str, max_results: int, api_key: str
    ) -> List[SearchResult]:
        """Execute a web search and return normalized results."""

    @abstractmethod
    async def test_connection(self, api_key: Optional[str]) -> SearchConnectionResult:
        """Validate the search provider API key."""
