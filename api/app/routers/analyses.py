"""POST /api/analyses (start) and GET /api/analyses/{id} (status + result)."""

import asyncio
import hashlib
import hmac
import re
import secrets
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, Response, UploadFile
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import field_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.config import Settings, get_settings
from app.db.models import Analysis, AnalysisResult, Job
from app.db.session import get_session
from app.jobs import RUN_ANALYSIS, enqueue_analysis
from app.rate_limit import SlidingWindowRateLimiter
from app.schemas import CamelModel

router = APIRouter(prefix="/api", tags=["analyses"])

PDF_MAGIC = b"%PDF-"
PDF_CONTENT_TYPES = frozenset({"application/pdf", "application/x-pdf"})
CHUNK_BYTES = 64 * 1024
MAX_FILENAME_CHARS = 100
_UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._ ()-]+")

_settings = get_settings()
# Whole-request cap, counted while the body streams in (FastAPI/Starlette RequestBodyLimitMiddleware;
# it does not trust Content-Length). Room for the PDF plus the JD (up to 4 bytes per char) and
# multipart overhead. The PDF itself is then held to max_upload_bytes exactly while it is copied.
MAX_BODY_BYTES = _settings.max_upload_bytes + _settings.jd_max_chars * 4 + 64 * 1024


class AnalysisCreated(CamelModel):
    id: uuid.UUID
    delete_token: str


class AnalysisResultOut(CamelModel):
    score: int
    breakdown: dict[str, Any]
    requirements: list[dict[str, Any]]
    experience: dict[str, Any]
    summary: str
    suggestions: list[dict[str, Any]]
    guardrail_drops: int
    timings_ms: dict[str, Any]
    warnings: list[dict[str, Any]]
    extraction: dict[str, Any]


class AnalysisOut(CamelModel):
    id: uuid.UUID
    status: str
    is_demo: bool = False
    warming: bool = False
    error: str | None
    job_title: str | None
    cv_filename: str
    model_name: str | None
    created_at: datetime
    finished_at: datetime | None
    result: AnalysisResultOut | None

    @field_validator("created_at", "finished_at")
    @classmethod
    def _assume_utc(cls, value: datetime | None) -> datetime | None:
        # SQLite returns naive datetimes; everything is stored in UTC.
        return value.replace(tzinfo=UTC) if value is not None and value.tzinfo is None else value


def sanitize_filename(raw: str | None) -> str:
    """Display name only (the file on disk gets a random name): no path, safe characters, capped."""
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = _UNSAFE_FILENAME_CHARS.sub("_", name).strip(" ._")
    if not name:
        return "cv.pdf"
    if len(name) > MAX_FILENAME_CHARS:
        _stem, dot, ext = name.rpartition(".")
        keep = ext if dot and len(ext) <= 5 else ""
        name = name[: MAX_FILENAME_CHARS - len(keep) - 1].rstrip(" ._") + ("." + keep if keep else "")
    return name


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def client_ip(request: Request) -> str:
    # The API runs locally without a proxy, so X-Forwarded-For is not trusted (it is client-controlled).
    return request.client.host if request.client else "unknown"


def get_rate_limiter(request: Request) -> SlidingWindowRateLimiter:
    limiter: SlidingWindowRateLimiter = request.app.state.rate_limiter
    return limiter


def _save_pdf(cv: UploadFile, destination: Path, max_bytes: int) -> None:
    """Check the magic bytes, then copy in chunks, stopping as soon as the size limit is passed."""
    cv.file.seek(0)
    head = cv.file.read(len(PDF_MAGIC))
    if head != PDF_MAGIC:
        raise HTTPException(status_code=415, detail="The CV must be a PDF file.")
    total = len(head)
    try:
        with destination.open("xb") as out:
            out.write(head)
            while chunk := cv.file.read(CHUNK_BYTES):
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(status_code=413, detail=_too_large(max_bytes))
                out.write(chunk)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def _too_large(max_bytes: int) -> str:
    return f"The PDF is larger than {max_bytes // (1024 * 1024)} MB."


@router.post(
    "/analyses",
    status_code=202,
    response_model=AnalysisCreated,
    max_body_size=MAX_BODY_BYTES,
    # A plain def: FastAPI runs it in its threadpool, so the file I/O does not block the event loop.
    form_limits={"max_files": 1, "max_fields": 1, "max_part_size": _settings.jd_max_chars * 4 + 1024},
)
def create_analysis(
    request: Request,
    cv: Annotated[UploadFile, File(description="CV as a text-based PDF")],
    jd: Annotated[str, Form(description="Job description text")],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    limiter: Annotated[SlidingWindowRateLimiter, Depends(get_rate_limiter)],
) -> AnalysisCreated:
    ip = client_ip(request)
    wait = limiter.retry_after(ip)
    if wait is not None:
        raise HTTPException(
            status_code=429,
            detail=f"Too many analyses: {limiter.limit} per hour. Try again in {(wait + 59) // 60} min.",
            headers={"Retry-After": str(wait)},
        )

    jd_text = jd.replace("\x00", "").strip()
    if not settings.jd_min_chars <= len(jd_text) <= settings.jd_max_chars:
        raise HTTPException(
            status_code=422,
            detail=(
                f"The job description must be {settings.jd_min_chars}-{settings.jd_max_chars} characters "
                f"(it has {len(jd_text)})."
            ),
        )

    if (cv.content_type or "").split(";")[0].strip().lower() not in PDF_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="The CV must be a PDF file.")
    if cv.size is not None and cv.size > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=_too_large(settings.max_upload_bytes))

    upload_dir = Path(settings.upload_dir).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored = upload_dir / f"{secrets.token_hex(16)}.pdf"
    _save_pdf(cv, stored, settings.max_upload_bytes)

    delete_token = secrets.token_urlsafe(32)
    try:
        analysis = Analysis(
            id=uuid.uuid4(),
            delete_token_hash=hash_token(delete_token),
            status="queued",
            cv_filename=sanitize_filename(cv.filename),
            jd_text=jd_text,
            model_name=settings.ollama_chat_model,
        )
        session.add(analysis)
        session.flush()
        job = enqueue_analysis(session, analysis.id)
        job.payload = {**job.payload, "upload": stored.name}
        session.commit()
    except BaseException:
        session.rollback()
        stored.unlink(missing_ok=True)
        raise

    limiter.record(ip)
    return AnalysisCreated(id=analysis.id, delete_token=delete_token)


@router.get("/analyses/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: uuid.UUID, session: Annotated[Session, Depends(get_session)]) -> AnalysisOut:
    analysis = session.get(Analysis, analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    result = session.get(AnalysisResult, analysis_id) if analysis.status == "done" else None
    return AnalysisOut(
        id=analysis.id,
        status=analysis.status,
        warming=analysis.warming,
        error=analysis.error,
        job_title=analysis.job_title,
        cv_filename=analysis.cv_filename,
        model_name=analysis.model_name,
        created_at=analysis.created_at,
        finished_at=analysis.finished_at,
        result=None
        if result is None
        else AnalysisResultOut(
            score=result.score,
            breakdown=result.breakdown,
            requirements=result.requirements,
            experience=result.experience,
            summary=result.summary,
            suggestions=result.suggestions,
            guardrail_drops=result.guardrail_drops,
            timings_ms=result.timings_ms,
            warnings=result.warnings,
            extraction=result.extraction,
        ),
    )


# --- Delete ------------------------------------------------------------------------------------


def token_matches(token: str, stored_hash: str) -> bool:
    """Constant-time comparison of sha256(token) with the stored hash."""
    return hmac.compare_digest(hash_token(token).encode("ascii"), stored_hash.encode("ascii"))


@router.delete("/analyses/{analysis_id}", status_code=204)
def delete_analysis(
    analysis_id: uuid.UUID,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    x_delete_token: Annotated[str, Header(min_length=1, max_length=200)],
) -> Response:
    """Delete an analysis, its result and its queued job. Only the delete token returned at upload
    (kept in the uploader's browser) can do this."""
    analysis = session.get(Analysis, analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if not token_matches(x_delete_token, analysis.delete_token_hash):
        raise HTTPException(status_code=403, detail="This delete token does not match the analysis.")

    upload_dir = Path(settings.upload_dir).resolve()
    jobs = session.scalars(select(Job).where(Job.kind == RUN_ANALYSIS)).all()
    for job in jobs:
        if str(job.payload.get("analysis_id")) != str(analysis_id):
            continue
        upload = job.payload.get("upload")
        if isinstance(upload, str) and re.fullmatch(r"[0-9a-f]{32}\.pdf", upload):
            (upload_dir / upload).unlink(missing_ok=True)  # still queued: the PDF was never parsed
        if job.status != "running":
            session.delete(job)
    session.execute(delete(AnalysisResult).where(AnalysisResult.analysis_id == analysis_id))
    session.delete(analysis)
    session.commit()
    return Response(status_code=204)


# --- Progress events (SSE) -------------------------------------------------------------------

TERMINAL_STATUSES = frozenset({"done", "failed"})
EVENTS_POLL_SECONDS = 0.5
EVENTS_MAX_SECONDS = 20 * 60
EVENTS_KEEPALIVE_SECONDS = 15.0
EVENTS_RETRY_MS = 2000


def _snapshot(session: Session, analysis_id: uuid.UUID) -> dict[str, Any] | None:
    try:
        analysis = session.get(Analysis, analysis_id)
        if analysis is None:
            return None
        return {"status": analysis.status, "warming": analysis.warming, "error": analysis.error}
    finally:
        # End the read transaction: under WAL a long-lived one would keep seeing the old snapshot.
        session.rollback()


async def status_events(
    load: Callable[[], Awaitable[dict[str, Any] | None]],
    sleep: Callable[[float], Awaitable[None]],
    poll_seconds: float = EVENTS_POLL_SECONDS,
    max_seconds: float = EVENTS_MAX_SECONDS,
) -> AsyncIterator[ServerSentEvent]:
    """One "status" event per change of (status, warming), a keep-alive comment when quiet, and
    the end of the stream once the analysis is done or failed (or after max_seconds)."""
    last: dict[str, Any] | None = None
    waited = 0.0
    quiet = 0.0
    sequence = 0
    while True:
        snapshot = await load()
        if snapshot is None:
            yield ServerSentEvent(event="gone", data={"status": "gone"})
            return
        if snapshot != last:
            sequence += 1
            yield ServerSentEvent(event="status", data=snapshot, id=str(sequence), retry=EVENTS_RETRY_MS)
            last = snapshot
            quiet = 0.0
        elif quiet >= EVENTS_KEEPALIVE_SECONDS:
            yield ServerSentEvent(comment="keep-alive")
            quiet = 0.0
        if snapshot["status"] in TERMINAL_STATUSES or waited >= max_seconds:
            return
        await sleep(poll_seconds)
        waited += poll_seconds
        quiet += poll_seconds


def existing_analysis_id(
    analysis_id: uuid.UUID, session: Annotated[Session, Depends(get_session)]
) -> uuid.UUID:
    """404 before the stream starts (a generator's own body only runs once the response has begun)."""
    if _snapshot(session, analysis_id) is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return analysis_id


@router.get("/analyses/{analysis_id}/events", response_class=EventSourceResponse)
async def analysis_events(
    analysis_id: Annotated[uuid.UUID, Depends(existing_analysis_id)],
    # "request" scope: the session must outlive this function, because the stream runs after it.
    session: Annotated[Session, Depends(get_session, scope="request", use_cache=False)],
) -> AsyncIterator[ServerSentEvent]:
    """Server-sent progress events read from the database (the worker writes the status there)."""

    async def load() -> dict[str, Any] | None:
        return await run_in_threadpool(_snapshot, session, analysis_id)

    async for event in status_events(load, asyncio.sleep):
        yield event
