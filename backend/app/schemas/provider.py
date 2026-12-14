from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.providers.base import ModelDescriptor


class LLMProviderSummary(BaseModel):
    """Safe provider metadata returned to the frontend (never exposes raw API keys)."""

    provider_name: str
    display_name: str
    requires_api_key: bool
    supports_base_url: bool
    selected_model: str
    base_url: Optional[str] = None
    temperature: float
    max_tokens: int
    is_default: bool
    is_enabled: bool
    has_api_key: bool
    masked_api_key: Optional[str] = None
    last_test_status: str
    last_tested_at: Optional[datetime] = None
    available_models: List[ModelDescriptor]


class LLMProviderUpsertRequest(BaseModel):
    provider_name: str = Field(min_length=1, max_length=50)
    selected_model: str = Field(min_length=1, max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=512)
    base_url: Optional[str] = Field(default=None, max_length=512)
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=64, le=128000)
    set_as_default: bool = False


class LLMProviderUpdateRequest(BaseModel):
    selected_model: Optional[str] = Field(default=None, min_length=1, max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=512)
    base_url: Optional[str] = Field(default=None, max_length=512)
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None, ge=64, le=128000)


class LLMProviderTestRequest(BaseModel):
    api_key: Optional[str] = Field(default=None, max_length=512)
    model: Optional[str] = Field(default=None, max_length=120)
    base_url: Optional[str] = Field(default=None, max_length=512)


class SetDefaultProviderRequest(BaseModel):
    provider_name: str = Field(min_length=1, max_length=50)
    selected_model: Optional[str] = Field(default=None, max_length=120)
