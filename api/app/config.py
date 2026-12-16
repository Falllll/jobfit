"""Settings come from environment variables (and an optional .env file), never from code."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # SQLite for local development; any SQLAlchemy URL (e.g. postgresql+psycopg://...) works later.
    database_url: str = "sqlite:///./jobfit.db"

    # Ollama runs natively on the host with the GPU.
    # "ollama" (default) or "fake": no model at all, deterministic paths only (eval in CI, e2e tests).
    llm_backend: Literal["ollama", "fake"] = "ollama"
    ollama_host: str = "http://127.0.0.1:11434"
    ollama_chat_model: str = "granite4.1:8b-q4_K_M"
    ollama_embed_model: str = "qwen3-embedding:0.6b"
    # A cold start (model load) plus one structured answer can take over two minutes on an 8 GB GPU.
    ollama_timeout_seconds: float = 300.0

    # Browser origin of the Next.js app, for CORS.
    web_origin: str = "http://localhost:3000"

    # Uploaded CVs wait here (random file names) until the worker parses and deletes them.
    upload_dir: str = "uploads"
    max_upload_bytes: int = 5 * 1024 * 1024
    jd_min_chars: int = 200
    jd_max_chars: int = 20_000
    # New analyses per client IP per sliding hour (protects the one local GPU).
    rate_limit_per_hour: int = 5

    # Polling worker (python -m app.worker).
    worker_poll_seconds: float = 1.0
    # A job "running" longer than this at worker start-up was interrupted and is recovered.
    worker_stale_seconds: int = 900
    # Wait before retrying a job after an Ollama timeout.
    worker_retry_backoff_seconds: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
