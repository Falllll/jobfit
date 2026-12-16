import asyncio
from typing import Any

import httpx
import pytest
from ollama import ResponseError

from app.llm import LLMError, LLMUnavailableError, OllamaClient


def client_raising(
    monkeypatch: pytest.MonkeyPatch, exc: BaseException | None, seen: dict[str, Any]
) -> OllamaClient:
    client = OllamaClient("http://127.0.0.1:9", 1.0, "chat-model", "embed-model")

    async def fake_chat(**kwargs: Any) -> Any:
        seen.update(kwargs)
        if exc is not None:
            raise exc

        class Message:
            content = '{"ok": true}'

        class Reply:
            message = Message()

        return Reply()

    monkeypatch.setattr(client._client, "chat", fake_chat)
    return client


def test_generate_json_sends_schema_and_temperature_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    client = client_raising(monkeypatch, None, seen)
    assert asyncio.run(client.generate_json("sys", "user", {"type": "object"})) == '{"ok": true}'
    assert seen["model"] == "chat-model"
    assert seen["format"] == {"type": "object"}
    assert seen["options"] == {"temperature": 0}
    assert [m["role"] for m in seen["messages"]] == ["system", "user"]


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (httpx.ReadTimeout("slow"), LLMUnavailableError),
        (ConnectionError("refused"), LLMUnavailableError),
        (ResponseError("model not found", 404), LLMError),
    ],
)
def test_errors_are_mapped(
    monkeypatch: pytest.MonkeyPatch, exc: BaseException, expected: type[Exception]
) -> None:
    client = client_raising(monkeypatch, exc, {})
    with pytest.raises(expected):
        asyncio.run(client.generate_json("s", "u", {}))
