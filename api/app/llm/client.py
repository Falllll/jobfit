"""The only door to the language model. Everything else depends on the LLMClient protocol,
so tests (and CI, which has no GPU) use a fake instead of Ollama."""

from dataclasses import dataclass, field
from typing import Protocol

import httpx
from ollama import AsyncClient, ResponseError


@dataclass(frozen=True)
class LLMStatus:
    reachable: bool
    available_models: frozenset[str] = field(default_factory=frozenset)
    error: str | None = None

    def has_model(self, name: str) -> bool:
        return name in self.available_models


class LLMClient(Protocol):
    async def status(self) -> LLMStatus: ...


class OllamaClient:
    def __init__(self, host: str, timeout_seconds: float) -> None:
        self._client = AsyncClient(host=host, timeout=timeout_seconds)

    async def status(self) -> LLMStatus:
        try:
            listed = await self._client.list()
        except (httpx.HTTPError, ResponseError, ConnectionError) as exc:
            return LLMStatus(reachable=False, error=type(exc).__name__)
        names = frozenset(model.model for model in listed.models if model.model)
        return LLMStatus(reachable=True, available_models=names)
