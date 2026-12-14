from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NotePilot"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    BACKEND_CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    JWT_SECRET_KEY: str = "dev-only-jwt-secret-change-in-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    MASTER_ENCRYPTION_KEY: str = "dev-only-master-encryption-key-change-me"

    DATABASE_URL: str = (
        "postgresql+psycopg://notepilot:notepilot_dev_password@localhost:5432/notepilot"
    )

    DEFAULT_LLM_PROVIDER: str = "groq"
    DEFAULT_LLM_MODEL: str = "openai/gpt-oss-120b"

    MAX_UPLOAD_SIZE_MB: int = 10
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
