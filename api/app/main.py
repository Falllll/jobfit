from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.llm import LLMClient, build_llm_client
from app.rate_limit import SlidingWindowRateLimiter
from app.routers import analyses, demo, health

RATE_LIMIT_WINDOW_SECONDS = 3600


def create_app(llm: LLMClient | None = None) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.llm = llm or build_llm_client(settings)
        yield

    app = FastAPI(title="JobFit API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Delete-Token"],
    )
    app.state.rate_limiter = SlidingWindowRateLimiter(settings.rate_limit_per_hour, RATE_LIMIT_WINDOW_SECONDS)
    app.include_router(health.router)
    app.include_router(analyses.router)
    app.include_router(demo.router)
    return app


app = create_app()
