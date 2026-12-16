import asyncio
import json
import uuid
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Analysis
from app.routers.analyses import status_events


def collect(snapshots: list[dict[str, Any] | None], **kwargs: float) -> tuple[list[Any], list[float]]:
    remaining = list(snapshots)
    slept: list[float] = []

    async def load() -> dict[str, Any] | None:
        return remaining.pop(0) if len(remaining) > 1 else remaining[0]

    async def sleep(seconds: float) -> None:
        slept.append(seconds)

    async def run() -> list[Any]:
        return [event async for event in status_events(load, sleep, **kwargs)]

    return asyncio.run(run()), slept


def snap(status: str, warming: bool = False) -> dict[str, Any]:
    return {"status": status, "warming": warming, "error": None}


def test_one_event_per_change_and_the_stream_ends_when_done() -> None:
    events, _ = collect(
        [
            snap("queued"),
            snap("queued"),
            snap("extracting", True),
            snap("extracting", True),
            snap("matching"),
            snap("done"),
        ]
    )
    assert [e.data["status"] for e in events] == ["queued", "extracting", "matching", "done"]
    assert events[1].data["warming"] is True
    assert [e.id for e in events] == ["1", "2", "3", "4"]
    assert all(e.event == "status" for e in events)


def test_keep_alive_comment_when_nothing_changes() -> None:
    events, _ = collect([snap("extracting")] * 40 + [snap("failed")], poll_seconds=1.0)
    assert any(e.comment == "keep-alive" for e in events)
    assert events[-1].data["status"] == "failed"


def test_stream_stops_after_the_maximum_time() -> None:
    events, slept = collect([snap("extracting")], poll_seconds=1.0, max_seconds=5.0)
    assert sum(slept) == 5.0
    assert events[0].data["status"] == "extracting"


def test_deleted_analysis_ends_the_stream() -> None:
    events, _ = collect([snap("parsing"), None])
    assert events[-1].event == "gone"


def parse_sse(body: str) -> list[dict[str, Any]]:
    events = []
    for block in body.strip().split("\n\n"):
        fields = dict(
            line.split(": ", 1) for line in block.splitlines() if not line.startswith(":") and ": " in line
        )
        if "data" in fields:
            events.append({**fields, "data": json.loads(fields["data"])})
    return events


def test_endpoint_streams_the_status_of_a_finished_analysis(
    make_client: Callable[..., TestClient], session_factory: sessionmaker[Session]
) -> None:
    with session_factory() as session:
        analysis = Analysis(
            delete_token_hash="0" * 64, cv_filename="cv.pdf", jd_text="x", status="failed", error="Nope."
        )
        session.add(analysis)
        session.commit()
        analysis_id = analysis.id

    response = make_client().get(f"/api/analyses/{analysis_id}/events")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    assert events == [
        {
            "event": "status",
            "id": "1",
            "retry": "2000",
            "data": {"status": "failed", "warming": False, "error": "Nope."},
        }
    ]


def test_endpoint_unknown_id_is_404(make_client: Callable[..., TestClient]) -> None:
    client = make_client()
    assert client.get(f"/api/analyses/{uuid.uuid4()}/events").status_code == 404
    assert client.get("/api/analyses/not-a-uuid/events").status_code == 422
