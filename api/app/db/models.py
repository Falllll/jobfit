"""Tables from DESIGN.md §4, in portable types (SQLite now, Postgres later), plus the
`jobs` table that replaces Redis/arq (override): a worker process polls it."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Uuid,
)
from sqlalchemy import false as sa_false
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

ANALYSIS_STATUSES = ("queued", "parsing", "extracting", "matching", "writing", "done", "failed")
JOB_STATUSES = ("pending", "running", "done", "failed")


def utcnow() -> datetime:
    return datetime.now(UTC)


def _in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} in ({quoted})"


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint(_in("status", ANALYSIS_STATUSES), name="ck_analyses_status"),
        Index("ix_analyses_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    delete_token_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="queued")
    error: Mapped[str | None] = mapped_column(Text)
    job_title: Mapped[str | None] = mapped_column(Text)
    cv_filename: Mapped[str] = mapped_column(Text)
    jd_text: Mapped[str] = mapped_column(Text)
    model_name: Mapped[str | None] = mapped_column(String(128))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    # True while the worker waits for Ollama to load the chat model (cold start), for the progress view.
    warming: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa_false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    __table_args__ = (CheckConstraint("score between 0 and 100", name="ck_analysis_results_score"),)

    analysis_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("analyses.id", ondelete="CASCADE"), primary_key=True
    )
    score: Mapped[int] = mapped_column(SmallInteger)
    breakdown: Mapped[dict[str, Any]] = mapped_column(JSON)
    requirements: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    experience: Mapped[dict[str, Any]] = mapped_column(JSON)
    summary: Mapped[str] = mapped_column(Text)
    suggestions: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    guardrail_drops: Mapped[int] = mapped_column(Integer, default=0)
    timings_ms: Mapped[dict[str, Any]] = mapped_column(JSON)
    # PDF extraction warnings shown on the report: [{code, message}]
    warnings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    # How the JD requirements were extracted: {method: "llm" | "deterministic", ...}
    extraction: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    model_name: Mapped[str] = mapped_column(String(128))
    pairs: Mapped[int] = mapped_column(Integer)
    requirement_precision: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    requirement_recall: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    skill_precision: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    skill_recall: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    avg_seconds: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Job(Base):
    """A unit of background work. The worker claims the oldest pending job whose
    run_after has passed, sets it to running, and records attempts/errors."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(_in("status", JOB_STATUSES), name="ck_jobs_status"),
        Index("ix_jobs_pending", "status", "run_after"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(64))  # e.g. "run_analysis"
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)  # e.g. {"analysis_id": "..."}
    status: Mapped[str] = mapped_column(String(16), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=2)  # DESIGN: retry once on Ollama timeout
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
