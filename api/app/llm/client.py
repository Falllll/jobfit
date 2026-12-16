"""The only door to the language model. Everything else depends on the LLMClient protocol,
so tests (and CI, which has no GPU) use a fake instead of Ollama."""

from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx
from ollama import AsyncClient, ResponseError


@dataclass(frozen=True)
class LLMStatus:
    reachable: bool
    available_models: frozenset[str] = field(default_factory=frozenset)
    error: str | None = None

    def has_model(self, name: str) -> bool:
        return name in self.available_models


class LLMUnavailableError(Exception):
    """Ollama timed out or could not be reached. The worker retries the job once for this."""


class LLMError(Exception):
    """Ollama answered with an error (e.g. model missing). Not retried; callers fall back."""


class LLMClient(Protocol):
    async def status(self) -> LLMStatus: ...

    async def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        """One chat turn constrained to a JSON schema, temperature 0. Returns the raw text."""
        ...

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """One embedding vector per text, in order."""
        ...

    async def chat_model_loaded(self) -> bool:
        """True when the chat model is already in memory (no cold start). True when unknown."""
        ...


class OllamaClient:
    def __init__(
        self, host: str, timeout_seconds: float, chat_model: str = "", embed_model: str = ""
    ) -> None:
        self._client = AsyncClient(host=host, timeout=timeout_seconds)
        self.chat_model = chat_model
        self.embed_model = embed_model

    async def status(self) -> LLMStatus:
        try:
            listed = await self._client.list()
        except (httpx.HTTPError, ResponseError, ConnectionError) as exc:
            return LLMStatus(reachable=False, error=type(exc).__name__)
        names = frozenset(model.model for model in listed.models if model.model)
        return LLMStatus(reachable=True, available_models=names)

    async def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        # ollama 0.6.5: AsyncClient.chat(model, messages, *, format=<JSON schema dict>, options=...)
        try:
            response = await self._client.chat(
                model=self.chat_model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                format=schema,
                options={"temperature": 0},
            )
        except httpx.TimeoutException as exc:
            raise LLMUnavailableError("Ollama timed out") from exc
        except (ConnectionError, httpx.ConnectError) as exc:
            raise LLMUnavailableError("Ollama is not reachable") from exc
        except ResponseError as exc:
            raise LLMError(f"Ollama error {exc.status_code}") from exc
        return response.message.content or ""

    async def chat_model_loaded(self) -> bool:
        # ollama 0.6.5: AsyncClient.ps() -> ProcessResponse.models[].model / .name
        try:
            running = await self._client.ps()
        except (httpx.HTTPError, ResponseError, ConnectionError):
            return True  # unknown: do not claim a cold start; the real call will report the error
        names = {name for m in running.models for name in (m.model, m.name) if name}
        return self.chat_model in names

    async def embed(self, texts: list[str]) -> list[list[float]]:
        # ollama 0.6.5: AsyncClient.embed(model, input=list[str]) -> EmbedResponse.embeddings
        if not texts:
            return []
        try:
            response = await self._client.embed(model=self.embed_model, input=texts)
        except httpx.TimeoutException as exc:
            raise LLMUnavailableError("Ollama timed out") from exc
        except (ConnectionError, httpx.ConnectError) as exc:
            raise LLMUnavailableError("Ollama is not reachable") from exc
        except ResponseError as exc:
            raise LLMError(f"Ollama error {exc.status_code}") from exc
        vectors = [list(vector) for vector in response.embeddings]
        if len(vectors) != len(texts):
            raise LLMError("Ollama returned the wrong number of embeddings")
        return vectors
