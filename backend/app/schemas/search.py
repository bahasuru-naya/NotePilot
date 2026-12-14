from typing import Literal, Optional

from pydantic import BaseModel, Field


class SearchProviderSummary(BaseModel):
    provider_name: str
    display_name: str
    is_default: bool
    auto_search_enabled: bool
    max_results: int
    search_trigger_mode: str
    has_api_key: bool
    masked_api_key: Optional[str] = None
    last_test_status: str


class SearchProviderUpsertRequest(BaseModel):
    provider_name: str = Field(min_length=1, max_length=50)
    api_key: Optional[str] = Field(default=None, max_length=512)
    auto_search_enabled: bool = False
    max_results: int = Field(default=5, ge=1, le=10)
    search_trigger_mode: Literal["auto", "always", "manual"] = "auto"
    set_as_default: bool = True


class SearchProviderTestRequest(BaseModel):
    api_key: Optional[str] = Field(default=None, max_length=512)
