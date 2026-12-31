from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    auth,
    chat,
    enhancement,
    graph,
    health,
    knowledge,
    learning,
    notes,
    observability,
    providers,
    search,
    tasks,
)
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.middleware.rate_limit import RateLimitMiddleware
from app.database.base import Base
from app.database.session import engine
import app.models  # noqa: F401

configure_logging()
settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI):
    if settings.DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="NotePilot Agentic AI Intelligent Note-Taking & PKM API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(
    RateLimitMiddleware,
    requests_per_minute=settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(notes.router)
app.include_router(enhancement.router)
app.include_router(providers.router)
app.include_router(search.router)
app.include_router(knowledge.router)
app.include_router(graph.router)
app.include_router(tasks.router)
app.include_router(learning.router)
app.include_router(chat.router)
app.include_router(observability.router)
