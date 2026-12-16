from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.config import Settings, get_settings
from app.db.session import get_session, make_engine
from app.llm import LLMError, LLMStatus
from app.llm.offline import bag_of_words  # noqa: F401 - re-exported for tests
from app.main import create_app
from app.taxonomy_loader import get_taxonomy
from app.worker import WorkerContext

API_ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 16)


class FakeLLM:
    """Stands in for Ollama: CI has no GPU and tests must not need a running model.

    `json_replies` are returned by generate_json in order; an Exception instance is raised instead.
    With no scripted reply left it raises LLMError (the pipeline then uses the deterministic path).
    Every call is recorded in `calls` as (system, user, schema)."""

    def __init__(
        self,
        status: LLMStatus | None = None,
        json_replies: list[str | Exception] | None = None,
        embedder: Callable[[str], list[float]] | None = None,
        loaded: bool = True,
    ) -> None:
        self.loaded = loaded
        self._status = status or all_models_pulled()
        self.json_replies = list(json_replies or [])
        self.embedder = embedder
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.embedded: list[str] = []

    async def status(self) -> LLMStatus:
        return self._status

    async def chat_model_loaded(self) -> bool:
        return self.loaded

    async def generate_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        self.calls.append((system, user, schema))
        if not self.json_replies:
            # Unscripted: behave like an Ollama error, so the pipeline takes the deterministic path.
            raise LLMError("FakeLLM has no scripted reply")
        reply = self.json_replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Deterministic vectors from `embedder`; without one, behave like an Ollama error
        (the analysis then runs without the semantic part)."""
        self.embedded.extend(texts)
        if self.embedder is None:
            raise LLMError("FakeLLM has no embedder")
        return [self.embedder(text) for text in texts]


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
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def upload_dir(tmp_path: Path) -> Path:
    path = tmp_path / "uploads"
    path.mkdir()
    return path


@pytest.fixture
def settings(upload_dir: Path) -> Settings:
    return Settings(upload_dir=str(upload_dir), worker_retry_backoff_seconds=30)


@pytest.fixture
def make_client(engine: Engine, settings: Settings) -> Iterator[Callable[..., TestClient]]:
    clients: list[TestClient] = []

    def factory(status: LLMStatus | None = None) -> TestClient:
        app = create_app(llm=FakeLLM(status or all_models_pulled()))

        def session_override() -> Iterator[Session]:
            with sessionmaker(bind=engine)() as session:
                yield session

        app.dependency_overrides[get_session] = session_override
        app.dependency_overrides[get_settings] = lambda: settings
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def make_worker(session_factory: sessionmaker[Session], settings: Settings) -> Callable[..., WorkerContext]:
    def factory(llm: FakeLLM | None = None) -> WorkerContext:
        return WorkerContext(
            session_factory=session_factory,
            llm=llm or FakeLLM(),
            settings=settings,
            taxonomy=get_taxonomy(),
            today=lambda: TODAY,
            model_name=settings.ollama_chat_model,
        )

    return factory
