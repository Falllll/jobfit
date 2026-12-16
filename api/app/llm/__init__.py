from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.config import Settings

from app.llm.client import LLMClient, LLMError, LLMStatus, LLMUnavailableError, OllamaClient

__all__ = ["LLMClient", "LLMError", "LLMStatus", "LLMUnavailableError", "OllamaClient", "build_llm_client"]


def build_llm_client(settings: "Settings") -> LLMClient:
    """The configured backend: Ollama, or the offline stand-in when LLM_BACKEND=fake."""
    if settings.llm_backend == "fake":
        from app.llm.offline import OfflineLLM

        return OfflineLLM(settings.ollama_chat_model, settings.ollama_embed_model)
    return OllamaClient(
        settings.ollama_host,
        settings.ollama_timeout_seconds,
        settings.ollama_chat_model,
        settings.ollama_embed_model,
    )
