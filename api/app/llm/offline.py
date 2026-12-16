"""An LLM client that needs no model: for CI eval runs and the e2e suite (LLM_BACKEND=fake).

generate_json always raises LLMError, so extraction and writing take their deterministic paths;
embed returns hashed bag-of-words vectors, so semantic matching still runs and is repeatable.
Never used unless configured: the default backend is Ollama.
"""

import re
import zlib
from typing import Any

from app.llm.client import LLMError, LLMStatus

OFFLINE_MODEL_NAME = "offline (no LLM)"
_WORD = re.compile(r"[a-z0-9+#.]+")


def bag_of_words(text: str, dims: int = 256) -> list[float]:
    """Hashed word counts with a crude plural strip. Similar wording -> similar vectors."""
    body = text.split("Query: ", 1)[-1].lower()
    vector = [0.0] * dims
    for word in _WORD.findall(body):
        vector[zlib.crc32(word.rstrip("s").encode()) % dims] += 1.0
    return vector


class OfflineLLM:
    def __init__(self, chat_model: str = OFFLINE_MODEL_NAME, embed_model: str = OFFLINE_MODEL_NAME) -> None:
        self.chat_model = chat_model
        self.embed_model = embed_model

    async def status(self) -> LLMStatus:
        return LLMStatus(reachable=True, available_models=frozenset({self.chat_model, self.embed_model}))

    async def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        raise LLMError("offline backend: no generation")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [bag_of_words(text) for text in texts]

    async def chat_model_loaded(self) -> bool:
        return True
