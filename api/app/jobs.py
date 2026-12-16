"""The `jobs` table as a queue (replaces Redis/arq). One worker process polls it.

Claiming is a single `UPDATE ... WHERE id = (oldest due pending job) AND status = 'pending'
RETURNING ...` statement, so two pollers can never claim the same job (SQLite >= 3.35 and
PostgreSQL both support RETURNING).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import Analysis, Job, utcnow

RUN_ANALYSIS = "run_analysis"
# Payload keys that hold CV-derived data between attempts; removed once the job is finished.
PRIVATE_PAYLOAD_KEYS = frozenset({"parsed"})
INTERRUPTED_MESSAGE = "The analysis was interrupted too many times. Please try again."


@dataclass(frozen=True)
class ClaimedJob:
    id: uuid.UUID
    kind: str
    payload: dict[str, Any]
    attempts: int
    max_attempts: int


def public_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in payload.items() if key not in PRIVATE_PAYLOAD_KEYS}


def enqueue_analysis(session: Session, analysis_id: uuid.UUID, now: datetime | None = None) -> Job:
    """Add the job row for an analysis (caller commits, together with the analysis row)."""
    job = Job(kind=RUN_ANALYSIS, payload={"analysis_id": str(analysis_id)}, run_after=now or utcnow())
    session.add(job)
    return job


def claim_next(session: Session, now: datetime | None = None) -> ClaimedJob | None:
    now = now or utcnow()
    oldest_due = (
        select(Job.id)
        .where(Job.status == "pending", Job.run_after <= now)
        .order_by(Job.run_after, Job.created_at)
        .limit(1)
        .scalar_subquery()
    )
    statement = (
        update(Job)
        .where(Job.id == oldest_due, Job.status == "pending")
        .values(status="running", locked_at=now, attempts=Job.attempts + 1)
        .returning(Job.id, Job.kind, Job.payload, Job.attempts, Job.max_attempts)
        .execution_options(synchronize_session=False)
    )
    row = session.execute(statement).one_or_none()
    session.commit()
    if row is None:
        return None
    return ClaimedJob(row.id, row.kind, dict(row.payload), row.attempts, row.max_attempts)


def mark_done(session: Session, job_id: uuid.UUID, now: datetime | None = None) -> None:
    session.execute(
        update(Job)
        .where(Job.id == job_id)
        .values(status="done", finished_at=now or utcnow(), locked_at=None, last_error=None)
        .execution_options(synchronize_session=False)
    )
    session.commit()


def mark_failed(session: Session, job_id: uuid.UUID, error: str, now: datetime | None = None) -> None:
    session.execute(
        update(Job)
        .where(Job.id == job_id)
        .values(status="failed", finished_at=now or utcnow(), locked_at=None, last_error=error[:2000])
        .execution_options(synchronize_session=False)
    )
    session.commit()


def schedule_retry(
    session: Session, job_id: uuid.UUID, error: str, backoff: timedelta, now: datetime | None = None
) -> None:
    session.execute(
        update(Job)
        .where(Job.id == job_id)
        .values(
            status="pending", run_after=(now or utcnow()) + backoff, locked_at=None, last_error=error[:2000]
        )
        .execution_options(synchronize_session=False)
    )
    session.commit()


def release(session: Session, job_id: uuid.UUID, now: datetime | None = None) -> None:
    """Hand an interrupted job back (worker shutting down): the attempt does not count."""
    session.execute(
        update(Job)
        .where(Job.id == job_id, Job.status == "running")
        .values(status="pending", run_after=now or utcnow(), locked_at=None, attempts=Job.attempts - 1)
        .execution_options(synchronize_session=False)
    )
    session.commit()


def update_payload(session: Session, job_id: uuid.UUID, payload: dict[str, Any]) -> None:
    session.execute(
        update(Job)
        .where(Job.id == job_id)
        .values(payload=payload)
        .execution_options(synchronize_session=False)
    )
    session.commit()


def recover_stale(session: Session, stale_after: timedelta, now: datetime | None = None) -> tuple[int, int]:
    """Jobs left "running" by a crashed worker: back to pending, or failed when out of attempts.

    Returns (requeued, failed)."""
    now = now or utcnow()
    cutoff = now - stale_after
    stale = session.execute(
        select(Job.id, Job.payload, Job.attempts, Job.max_attempts).where(
            Job.status == "running", Job.locked_at < cutoff
        )
    ).all()
    requeued = failed = 0
    for row in stale:
        if row.attempts < row.max_attempts:
            session.execute(
                update(Job)
                .where(Job.id == row.id)
                .values(status="pending", run_after=now, locked_at=None, last_error="recovered after a crash")
                .execution_options(synchronize_session=False)
            )
            _set_analysis(session, row.payload, status="queued", warming=False)
            requeued += 1
        else:
            session.execute(
                update(Job)
                .where(Job.id == row.id)
                .values(
                    status="failed",
                    finished_at=now,
                    locked_at=None,
                    last_error=INTERRUPTED_MESSAGE,
                    payload=public_payload(dict(row.payload)),
                )
                .execution_options(synchronize_session=False)
            )
            _set_analysis(
                session,
                row.payload,
                status="failed",
                error=INTERRUPTED_MESSAGE,
                warming=False,
                finished_at=now,
            )
            failed += 1
    session.commit()
    return requeued, failed


def _set_analysis(session: Session, payload: dict[str, Any], **values: Any) -> None:
    raw = payload.get("analysis_id")
    try:
        analysis_id = uuid.UUID(str(raw))
    except ValueError:
        return
    session.execute(
        update(Analysis)
        .where(Analysis.id == analysis_id, Analysis.status != "done")
        .values(**values)
        .execution_options(synchronize_session=False)
    )
