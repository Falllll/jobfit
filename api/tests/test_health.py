from collections.abc import Callable

from fastapi.testclient import TestClient

from app.config import get_settings
from app.llm import LLMStatus

ClientFactory = Callable[..., TestClient]


def test_health_reports_models_when_ollama_is_ready(make_client: ClientFactory) -> None:
    settings = get_settings()

    response = make_client().get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "database": True,
        "ollama": {"reachable": True, "chatModelPulled": True, "embedModelPulled": True},
        "model": settings.ollama_chat_model,
        "embeddingModel": settings.ollama_embed_model,
    }


def test_health_is_503_when_ollama_is_down(make_client: ClientFactory) -> None:
    response = make_client(LLMStatus(reachable=False, error="ConnectError")).get("/api/health")

    assert response.status_code == 503
    body = response.json()
    assert body["ok"] is False
    assert body["ollama"] == {"reachable": False, "chatModelPulled": False, "embedModelPulled": False}
    assert body["model"] == get_settings().ollama_chat_model


def test_health_is_503_when_a_model_is_not_pulled(make_client: ClientFactory) -> None:
    status = LLMStatus(reachable=True, available_models=frozenset({get_settings().ollama_chat_model}))

    response = make_client(status).get("/api/health")

    assert response.status_code == 503
    assert response.json()["ollama"] == {
        "reachable": True,
        "chatModelPulled": True,
        "embedModelPulled": False,
    }
