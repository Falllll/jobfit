from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.session import get_session
from app.llm import LLMClient

router = APIRouter(prefix="/api", tags=["health"])


class CamelModel(BaseModel):
    """JSON uses camelCase (like the web app); Python uses snake_case."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, serialize_by_alias=True)


class OllamaHealth(CamelModel):
    reachable: bool
    chat_model_pulled: bool
    embed_model_pulled: bool


class Health(CamelModel):
    ok: bool
    database: bool
    ollama: OllamaHealth
    model: str
    embedding_model: str


def get_llm(request: Request) -> LLMClient:
    llm: LLMClient = request.app.state.llm
    return llm


@router.get("/health", response_model=Health)
async def health(
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    llm: Annotated[LLMClient, Depends(get_llm)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Health:
    try:
        session.execute(text("select 1"))
        database = True
    except SQLAlchemyError:
        database = False

    status = await llm.status()
    ollama = OllamaHealth(
        reachable=status.reachable,
        chat_model_pulled=status.has_model(settings.ollama_chat_model),
        embed_model_pulled=status.has_model(settings.ollama_embed_model),
    )
    ok = database and ollama.reachable and ollama.chat_model_pulled and ollama.embed_model_pulled
    if not ok:
        response.status_code = 503

    return Health(
        ok=ok,
        database=database,
        ollama=ollama,
        model=settings.ollama_chat_model,
        embedding_model=settings.ollama_embed_model,
    )
