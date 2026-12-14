from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/api/health")
def health_check():
    """Service health probe without sensitive configuration leakage."""
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "default_llm_provider": settings.DEFAULT_LLM_PROVIDER,
    }
