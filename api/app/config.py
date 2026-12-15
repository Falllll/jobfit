"""Settings come from environment variables (and an optional .env file), never from code."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # SQLite for local development; any SQLAlchemy URL (e.g. postgresql+psycopg://...) works later.
    database_url: str = "sqlite:///./jobfit.db"

    # Ollama runs natively on the host with the GPU.
    ollama_host: str = "http://127.0.0.1:11434"
    ollama_chat_model: str = "granite4.1:8b-q4_K_M"
    ollama_embed_model: str = "qwen3-embedding:0.6b"
    ollama_timeout_seconds: float = 120.0

    # Browser origin of the Next.js app, for CORS.
    web_origin: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
