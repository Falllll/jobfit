from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Analysis, Job
from app.jobs import (
    INTERRUPTED_MESSAGE,
    claim_next,
    enqueue_analysis,
    recover_stale,
    release,
    schedule_retry,
)

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def add_analysis(session: Session, run_after: datetime = NOW) -> tuple[Analysis, Job]:
    analysis = Analysis(delete_token_hash="0" * 64, cv_filename="cv.pdf", jd_text="jd")
    session.add(analysis)
    session.flush()
    job = enqueue_analysis(session, analysis.id, now=run_after)
    session.commit()
    return analysis, job


def test_claim_takes_oldest_due_job_and_counts_the_attempt(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        _, later = add_analysis(session, NOW - timedelta(minutes=1))
        _, older = add_analysis(session, NOW - timedelta(minutes=5))
        _, future = add_analysis(session, NOW + timedelta(minutes=5))

        first = claim_next(session, NOW)
        second = claim_next(session, NOW)
        third = claim_next(session, NOW)

        assert first is not None
        assert first.id == older.id
        assert first.attempts == 1
        assert second is not None
        assert second.id == later.id
        assert third is None  # the future one is not due yet
        session.expire_all()
        row = session.get(Job, older.id)
        assert row is not None
        assert row.status == "running"
        assert row.locked_at is not None
        assert session.get(Job, future.id).status == "pending"  # type: ignore[union-attr]


def test_a_job_is_never_claimed_twice(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as a, session_factory() as b:
        add_analysis(a)
        claims = [claim_next(a, NOW), claim_next(b, NOW)]
    assert sum(1 for claim in claims if claim is not None) == 1


def test_retry_waits_for_backoff(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        add_analysis(session)
        job = claim_next(session, NOW)
        assert job is not None
        schedule_retry(session, job.id, "timeout", timedelta(seconds=30), now=NOW)

        assert claim_next(session, NOW + timedelta(seconds=10)) is None
        again = claim_next(session, NOW + timedelta(seconds=31))
        assert again is not None
        assert again.attempts == 2
        session.expire_all()
        assert session.get(Job, job.id).last_error == "timeout"  # type: ignore[union-attr]


def test_release_hands_the_job_back_without_using_an_attempt(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        add_analysis(session)
        job = claim_next(session, NOW)
        assert job is not None
        release(session, job.id, now=NOW)
        again = claim_next(session, NOW)
        assert again is not None
        assert again.attempts == 1


def test_stale_running_jobs_are_recovered(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        retry_analysis, _ = add_analysis(session)
        dead_analysis, _ = add_analysis(session)
        fresh_analysis, _ = add_analysis(session)
        jobs = {j.payload["analysis_id"]: j for j in session.scalars(select(Job))}

        long_ago = NOW - timedelta(hours=2)
        retry_job = jobs[str(retry_analysis.id)]
        retry_job.status, retry_job.locked_at, retry_job.attempts = "running", long_ago, 1
        dead_job = jobs[str(dead_analysis.id)]
        dead_job.status, dead_job.locked_at, dead_job.attempts = "running", long_ago, 2
        dead_job.payload = {**dead_job.payload, "parsed": {"lines": [["L1", "secret cv text", None]]}}
        fresh_job = jobs[str(fresh_analysis.id)]
        fresh_job.status, fresh_job.locked_at, fresh_job.attempts = "running", NOW - timedelta(seconds=5), 1
        session.commit()

        assert recover_stale(session, timedelta(minutes=15), now=NOW) == (1, 1)

        session.expire_all()
        assert session.get(Job, retry_job.id).status == "pending"  # type: ignore[union-attr]
        dead = session.get(Job, dead_job.id)
        assert dead is not None
        assert dead.status == "failed"
        assert "parsed" not in dead.payload
        assert session.get(Job, fresh_job.id).status == "running"  # type: ignore[union-attr]
        failed_analysis = session.get(Analysis, dead_analysis.id)
        assert failed_analysis is not None
        assert failed_analysis.status == "failed"
        assert failed_analysis.error == INTERRUPTED_MESSAGE
