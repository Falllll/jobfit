from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.llm import LLMClient, OllamaClient
from app.routers import health


def create_app(llm: LLMClient | None = None) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.llm = llm or OllamaClient(settings.ollama_host, settings.ollama_timeout_seconds)
        yield

    app = FastAPI(title="JobFit API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Delete-Token"],
    )
    app.include_router(health.router)
    return app


app = create_app()
