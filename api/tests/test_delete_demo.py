import subprocess
import sys
import uuid
from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Analysis, AnalysisResult, Job
from app.routers import demo
from app.routers.analyses import hash_token, token_matches
from tests.pdf_fixtures import SAMPLE_JD, pdf_bytes, write_text_cv


def upload(client: TestClient, tmp_path: Path) -> dict[str, str]:
    response = client.post(
        "/api/analyses",
        files={"cv": ("cv.pdf", pdf_bytes(write_text_cv, tmp_path), "application/pdf")},
        data={"jd": SAMPLE_JD},
    )
    assert response.status_code == 202
    body: dict[str, str] = response.json()
    return body


def test_token_comparison() -> None:
    stored = hash_token("secret-token")
    assert token_matches("secret-token", stored)
    assert not token_matches("secret-tokeN", stored)
    assert not token_matches("", stored)


def test_delete_needs_the_right_token(
    make_client: Callable[..., TestClient],
    session_factory: sessionmaker[Session],
    tmp_path: Path,
    upload_dir: Path,
) -> None:
    client = make_client()
    created = upload(client, tmp_path)
    url = f"/api/analyses/{created['id']}"

    assert client.delete(url).status_code == 422  # header missing
    assert client.delete(url, headers={"X-Delete-Token": "wrong"}).status_code == 403
    assert client.get(url).status_code == 200
    assert len(list(upload_dir.iterdir())) == 1

    assert client.delete(url, headers={"X-Delete-Token": created["deleteToken"]}).status_code == 204
    assert client.get(url).status_code == 404
    assert client.delete(url, headers={"X-Delete-Token": created["deleteToken"]}).status_code == 404
    with session_factory() as session:
        assert session.scalars(select(Job)).all() == []
    assert list(upload_dir.iterdir()) == []  # the queued, never-parsed PDF went with it


def test_delete_removes_a_finished_result(
    make_client: Callable[..., TestClient], session_factory: sessionmaker[Session]
) -> None:
    token = "t0ken"  # noqa: S105 - a test value
    with session_factory() as session:
        analysis = Analysis(
            delete_token_hash=hash_token(token), cv_filename="cv.pdf", jd_text="x", status="done"
        )
        session.add(analysis)
        session.flush()
        session.add(
            AnalysisResult(
                analysis_id=analysis.id,
                score=50,
                breakdown={},
                requirements=[],
                experience={},
                summary="s",
                suggestions=[],
                timings_ms={},
            )
        )
        session.commit()
        analysis_id = analysis.id

    client = make_client()
    assert client.delete(f"/api/analyses/{analysis_id}", headers={"X-Delete-Token": token}).status_code == 204
    with session_factory() as session:
        assert session.get(AnalysisResult, analysis_id) is None


def test_delete_unknown_or_bad_id(make_client: Callable[..., TestClient]) -> None:
    client = make_client()
    assert client.delete(f"/api/analyses/{uuid.uuid4()}", headers={"X-Delete-Token": "x"}).status_code == 404
    assert client.delete("/api/analyses/nope", headers={"X-Delete-Token": "x"}).status_code == 422


def test_demo_serves_three_finished_reports(make_client: Callable[..., TestClient]) -> None:
    body = make_client().get("/api/demo").json()
    assert body["note"]
    assert len(body["reports"]) == 3
    for report in body["reports"]:
        assert report["isDemo"] is True
        assert report["status"] == "done"
        assert 0 <= report["result"]["score"] <= 100
        assert report["result"]["requirements"]


def test_demo_works_with_ollama_on_a_dead_port(tmp_path: Path) -> None:
    """A fresh API process pointed at a port nothing listens on still serves the demo."""
    script = (
        "from fastapi.testclient import TestClient\n"
        "from app.main import create_app\n"
        "with TestClient(create_app()) as c:\n"
        "    r = c.get('/api/demo')\n"
        "    assert r.status_code == 200, r.status_code\n"
        "    assert len(r.json()['reports']) == 3\n"
        "    h = c.get('/api/health').json()\n"
        "    print('ollama reachable:', h['ollama']['reachable'])\n"
    )
    env = {
        **__import__("os").environ,
        "OLLAMA_HOST": "http://127.0.0.1:9",
        "DATABASE_URL": f"sqlite:///{(tmp_path / 'demo.db').as_posix()}",
        "LLM_BACKEND": "ollama",
    }
    done = subprocess.run(  # noqa: S603 - fixed script, our own interpreter
        [sys.executable, "-c", script],
        cwd=Path(demo.__file__).resolve().parents[2],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    assert "ollama reachable: False" in done.stdout
