"""The polling worker: `python -m app.worker`. Run exactly one (there is one GPU).

Each claimed `run_analysis` job moves its analysis through
parsing -> extracting -> matching -> writing -> done, recording timings_ms per step.
The uploaded PDF is deleted right after parsing, on success and on failure. The parsed lines
are kept in the job payload only until the job finishes, so a retry after an Ollama timeout
does not need the (already deleted) PDF. CV text is never logged.
"""

import asyncio
import contextlib
import logging
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.core.dates import YearMonth
from app.core.extraction import JobRequirements
from app.core.parsing import Line, NoTextLayerError, ParsedDocument, parse_pages
from app.core.report import build_report
from app.core.taxonomy import Taxonomy
from app.db.models import Analysis, AnalysisResult, utcnow
from app.db.session import get_session_factory
from app.jobs import (
    RUN_ANALYSIS,
    ClaimedJob,
    claim_next,
    mark_done,
    mark_failed,
    public_payload,
    recover_stale,
    release,
    schedule_retry,
    update_payload,
)
from app.llm import LLMClient, LLMUnavailableError, build_llm_client
from app.llm.embeddings import semantic_inputs
from app.llm.jd_extraction import extract_requirements_llm
from app.llm.writer import write_report
from app.pdf import PdfReadError, extract_pages
from app.taxonomy_loader import get_taxonomy

logger = logging.getLogger("jobfit.worker")

_UPLOAD_NAME = re.compile(r"^[0-9a-f]{32}\.pdf$")

OLLAMA_GAVE_UP_MESSAGE = (
    "The local model (Ollama) did not answer in time, even after a retry. "
    "Check that Ollama is running, then start a new analysis."
)
UNEXPECTED_MESSAGE = "Something went wrong while analysing this CV. Please try again."
UPLOAD_MISSING_MESSAGE = "The uploaded PDF is no longer available. Please upload it again."


class AnalysisFailedError(Exception):
    """A failure with a message the user can read; not retried."""


@dataclass
class WorkerContext:
    session_factory: sessionmaker[Session]
    llm: LLMClient
    settings: Settings
    taxonomy: Taxonomy
    today: Callable[[], date] = date.today
    timer: Callable[[], float] = time.perf_counter
    model_name: str = field(default="")


# --- Steps -------------------------------------------------------------------------------------


def _set_analysis(session: Session, analysis_id: uuid.UUID, **values: Any) -> None:
    session.execute(
        update(Analysis)
        .where(Analysis.id == analysis_id)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    session.commit()


def _doc_to_payload(doc: ParsedDocument) -> dict[str, Any]:
    return {
        "lines": [[line.id, line.text, line.section] for line in doc.lines],
        "warnings": list(doc.warnings),
    }


def _doc_from_payload(data: dict[str, Any]) -> ParsedDocument:
    lines = tuple(Line(id=str(i), text=str(t), section=s) for i, t, s in data["lines"])
    return ParsedDocument(lines=lines, warnings=tuple(data.get("warnings", [])))


def parse_upload(upload_dir: Path, upload_name: object) -> ParsedDocument:
    """Read and parse the uploaded PDF, then delete it whatever happened."""
    if not isinstance(upload_name, str) or not _UPLOAD_NAME.match(upload_name):
        raise AnalysisFailedError(UPLOAD_MISSING_MESSAGE)
    path = upload_dir / upload_name
    try:
        if not path.is_file():
            raise AnalysisFailedError(UPLOAD_MISSING_MESSAGE)
        try:
            return parse_pages(extract_pages(path))
        except (PdfReadError, NoTextLayerError) as exc:
            raise AnalysisFailedError(str(exc)) from exc
    finally:
        path.unlink(missing_ok=True)


async def extract_requirements(ctx: WorkerContext, jd_text: str) -> tuple[JobRequirements, dict[str, Any]]:
    """JD -> requirements: the LLM's structured output, or the deterministic extractor as fallback."""
    return await extract_requirements_llm(ctx.llm, jd_text, ctx.taxonomy)


async def run_analysis(ctx: WorkerContext, job: ClaimedJob) -> None:
    analysis_id = uuid.UUID(str(job.payload["analysis_id"]))
    payload = dict(job.payload)
    timings: dict[str, int] = dict(payload.get("timings_ms") or {})

    with ctx.session_factory() as session:
        analysis = session.get(Analysis, analysis_id)
        if analysis is None:
            raise AnalysisFailedError("The analysis no longer exists.")
        jd_text = analysis.jd_text

        # 1 Parse (skipped on a retry: the PDF is gone, the parsed lines are in the payload)
        if "parsed" in payload:
            doc = _doc_from_payload(payload["parsed"])
        else:
            _set_analysis(session, analysis_id, status="parsing", error=None)
            started = ctx.timer()
            # One job at a time in one worker process: blocking file and PDF work here is intended.
            doc = parse_upload(Path(ctx.settings.upload_dir).resolve(), payload.get("upload"))  # noqa: ASYNC240
            timings["parsing"] = _ms(ctx.timer() - started)
            payload["parsed"] = _doc_to_payload(doc)
            payload["timings_ms"] = timings
            update_payload(session, job.id, payload)

        # 2 Extract JD requirements (the first model call: say so when the model must load first)
        cold = not await ctx.llm.chat_model_loaded()
        _set_analysis(session, analysis_id, status="extracting", warming=cold)
        started = ctx.timer()
        requirements, extraction_meta = await extract_requirements(ctx, jd_text)
        timings["extracting"] = _ms(ctx.timer() - started)
        extraction_meta["coldStart"] = cold

        # 3-5 CV facts, matching, score, and the template summary
        _set_analysis(session, analysis_id, status="matching", warming=False)
        started = ctx.timer()
        today = ctx.today()
        semantic, semantic_meta = await semantic_inputs(ctx.llm, doc, requirements, jd_text)
        report = build_report(
            doc,
            requirements,
            ctx.taxonomy,
            YearMonth(today.year, today.month),
            {**extraction_meta, **semantic_meta},
            semantic,
        )
        timings["matching"] = _ms(ctx.timer() - started)

        # 6 Write: the model sees only the evidence JSON; guardrails check its suggestions
        _set_analysis(session, analysis_id, status="writing")
        started = ctx.timer()
        report, writer_meta = await write_report(ctx.llm, report, doc, ctx.taxonomy)
        report = replace(report, extraction={**report.extraction, **writer_meta})
        timings["writing"] = _ms(ctx.timer() - started)
        timings["total"] = sum(v for k, v in timings.items() if k != "total")
        session.merge(
            AnalysisResult(
                analysis_id=analysis_id,
                score=report.score,
                breakdown=report.breakdown,
                requirements=report.requirements,
                experience=report.experience,
                summary=report.summary,
                suggestions=report.suggestions,
                guardrail_drops=report.guardrail_drops,
                timings_ms=timings,
                warnings=report.warnings,
                extraction=report.extraction,
            )
        )
        session.execute(
            update(Analysis)
            .where(Analysis.id == analysis_id)
            .values(
                status="done",
                error=None,
                warming=False,
                finished_at=utcnow(),
                job_title=requirements.job_title,
            )
            .execution_options(synchronize_session=False)
        )
        session.commit()
        update_payload(session, job.id, public_payload(payload))
        logger.info(
            "analysis %s done: score=%s method=%s writer=%s guardrail_drops=%s timings_ms=%s",
            analysis_id,
            report.score,
            report.extraction.get("method"),
            report.extraction.get("writer"),
            report.guardrail_drops,
            timings,
        )


def _ms(seconds: float) -> int:
    return round(seconds * 1000)


# --- Job handling ------------------------------------------------------------------------------


def _analysis_id(job: ClaimedJob) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(job.payload.get("analysis_id")))
    except ValueError:
        return None


def _fail(ctx: WorkerContext, job: ClaimedJob, message: str) -> None:
    with ctx.session_factory() as session:
        analysis_id = _analysis_id(job)
        if analysis_id is not None:
            _set_analysis(
                session, analysis_id, status="failed", error=message, warming=False, finished_at=utcnow()
            )
        update_payload(session, job.id, public_payload(job.payload))
        mark_failed(session, job.id, message)


async def process_job(ctx: WorkerContext, job: ClaimedJob) -> None:
    if job.kind != RUN_ANALYSIS:
        logger.error("job %s has unknown kind %r", job.id, job.kind)
        _fail(ctx, job, f"Unknown job kind {job.kind!r}.")
        return
    try:
        await run_analysis(ctx, job)
    except LLMUnavailableError as exc:
        _handle_llm_unavailable(ctx, job, exc)
        return
    except AnalysisFailedError as exc:
        logger.info("job %s failed: %s", job.id, exc)
        _fail(ctx, job, str(exc))
        return
    except asyncio.CancelledError:
        logger.info("job %s interrupted; handing it back", job.id)
        with ctx.session_factory() as session:
            release(session, job.id)
            if (analysis_id := _analysis_id(job)) is not None:
                _set_analysis(session, analysis_id, status="queued", warming=False)
        raise
    except Exception as exc:
        # Type only: exception text could quote input, and CV text is never logged.
        logger.error("job %s crashed with %s", job.id, type(exc).__name__)
        _fail(ctx, job, UNEXPECTED_MESSAGE)
        return

    with ctx.session_factory() as session:
        mark_done(session, job.id)


def _handle_llm_unavailable(ctx: WorkerContext, job: ClaimedJob, exc: LLMUnavailableError) -> None:
    with ctx.session_factory() as session:
        if job.attempts < job.max_attempts:
            backoff = timedelta(seconds=ctx.settings.worker_retry_backoff_seconds)
            logger.warning("job %s: Ollama unavailable (%s); retrying in %s", job.id, exc, backoff)
            # The payload already holds the parsed lines, so the retry skips parsing.
            if (analysis_id := _analysis_id(job)) is not None:
                _set_analysis(session, analysis_id, status="queued", warming=False)
            schedule_retry(session, job.id, f"Ollama unavailable: {exc}", backoff)
            return
    logger.warning("job %s: Ollama unavailable (%s); giving up after %s attempts", job.id, exc, job.attempts)
    _fail(ctx, job, OLLAMA_GAVE_UP_MESSAGE)


async def run_worker(ctx: WorkerContext, stop: asyncio.Event | None = None, *, drain: bool = False) -> None:
    """Poll until `stop` is set (or, with drain=True, until no job is due: used by tests)."""
    stop = stop or asyncio.Event()
    with ctx.session_factory() as session:
        requeued, failed = recover_stale(session, timedelta(seconds=ctx.settings.worker_stale_seconds))
    if requeued or failed:
        logger.info("recovered stale jobs: %s requeued, %s failed", requeued, failed)

    while not stop.is_set():
        with ctx.session_factory() as session:
            job = claim_next(session)
        if job is None:
            if drain:
                return
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=ctx.settings.worker_poll_seconds)
            continue
        logger.info("job %s claimed (attempt %s of %s)", job.id, job.attempts, job.max_attempts)
        await process_job(ctx, job)


def build_context(settings: Settings | None = None) -> WorkerContext:
    settings = settings or get_settings()
    return WorkerContext(
        session_factory=get_session_factory(),
        llm=build_llm_client(settings),
        settings=settings,
        taxonomy=get_taxonomy(),
        model_name=settings.ollama_chat_model,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ctx = build_context()
    logger.info("worker started (poll every %ss); Ctrl+C to stop", ctx.settings.worker_poll_seconds)
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run_worker(ctx))
    logger.info("worker stopped")


if __name__ == "__main__":
    main()
