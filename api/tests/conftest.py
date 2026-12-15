from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.config import get_settings
from app.db.session import get_session, make_engine
from app.llm import LLMStatus
from app.main import create_app

API_ROOT = Path(__file__).resolve().parents[1]


class FakeLLM:
    """Stands in for Ollama: CI has no GPU and tests must not need a running model."""

    def __init__(self, status: LLMStatus) -> None:
        self._status = status

    async def status(self) -> LLMStatus:
        return self._status


def all_models_pulled() -> LLMStatus:
    settings = get_settings()
    return LLMStatus(
        reachable=True,
        available_models=frozenset({settings.ollama_chat_model, settings.ollama_embed_model}),
    )


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "alembic"))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")

    engine = make_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def make_client(engine: Engine) -> Iterator[object]:
    clients: list[TestClient] = []

    def factory(status: LLMStatus | None = None) -> TestClient:
        app = create_app(llm=FakeLLM(status or all_models_pulled()))

        def session_override() -> Iterator[Session]:
            with sessionmaker(bind=engine)() as session:
                yield session

        app.dependency_overrides[get_session] = session_override
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.__exit__(None, None, None)
