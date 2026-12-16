import hashlib
import uuid
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.db.models import Analysis, AnalysisResult, Job
from app.routers.analyses import MAX_BODY_BYTES, sanitize_filename
from tests.pdf_fixtures import SAMPLE_JD, pdf_bytes, write_text_cv

ClientFactory = Callable[..., TestClient]


@pytest.fixture
def cv_pdf(tmp_path: Path) -> bytes:
    return pdf_bytes(write_text_cv, tmp_path)


def post(
    client: TestClient,
    cv: bytes,
    jd: str = SAMPLE_JD,
    filename: str = "Jordan CV.pdf",
    content_type: str = "application/pdf",
):  # type: ignore[no-untyped-def]
    return client.post("/api/analyses", files={"cv": (filename, cv, content_type)}, data={"jd": jd})


def test_create_returns_202_and_queues_a_job(
    make_client: ClientFactory, cv_pdf: bytes, engine: Engine, upload_dir: Path
) -> None:
    response = post(make_client(), cv_pdf)

    assert response.status_code == 202
    body = response.json()
    assert set(body) == {"id", "deleteToken"}
    assert len(body["deleteToken"]) >= 32

    with Session(engine) as session:
        analysis = session.get(Analysis, uuid.UUID(body["id"]))
        assert analysis is not None
        assert analysis.status == "queued"
        assert analysis.cv_filename == "Jordan CV.pdf"
        assert analysis.jd_text == SAMPLE_JD.strip()
        assert analysis.delete_token_hash == hashlib.sha256(body["deleteToken"].encode()).hexdigest()
        job = session.scalars(select(Job)).one()
        assert job.kind == "run_analysis"
        assert job.status == "pending"
        assert job.payload["analysis_id"] == body["id"]

    # Stored under a random name, never the user's.
    stored = list(upload_dir.iterdir())
    assert len(stored) == 1
    assert stored[0].name == job.payload["upload"]
    assert "Jordan" not in stored[0].name
    assert stored[0].read_bytes() == cv_pdf


def test_get_returns_status_without_the_token_hash(make_client: ClientFactory, cv_pdf: bytes) -> None:
    client = make_client()
    created = post(client, cv_pdf).json()

    response = client.get(f"/api/analyses/{created['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "queued"
    assert body["result"] is None
    assert body["cvFilename"] == "Jordan CV.pdf"
    assert body["createdAt"].endswith(("Z", "+00:00"))
    assert "deleteTokenHash" not in body
    assert "delete_token_hash" not in body
    assert created["deleteToken"] not in response.text


def test_get_includes_the_result_when_done(make_client: ClientFactory, engine: Engine) -> None:
    client = make_client()
    with Session(engine) as session:
        analysis = Analysis(delete_token_hash="0" * 64, cv_filename="cv.pdf", jd_text="x", status="done")
        session.add(analysis)
        session.flush()
        session.add(
            AnalysisResult(
                analysis_id=analysis.id,
                score=70,
                breakdown={"components": {}},
                requirements=[],
                experience={},
                summary="s",
                suggestions=[],
                timings_ms={"total": 5},
            )
        )
        session.commit()
        analysis_id = analysis.id

    result = client.get(f"/api/analyses/{analysis_id}").json()["result"]

    assert result["score"] == 70
    assert result["timingsMs"] == {"total": 5}
    assert result["guardrailDrops"] == 0
    assert result["warnings"] == []


def test_get_unknown_is_404_and_bad_id_is_422(make_client: ClientFactory) -> None:
    client = make_client()
    assert client.get(f"/api/analyses/{uuid.uuid4()}").status_code == 404
    assert client.get("/api/analyses/not-a-uuid").status_code == 422


def test_rejects_bad_magic_bytes_even_with_pdf_content_type(
    make_client: ClientFactory, upload_dir: Path
) -> None:
    response = post(make_client(), b"<html>not a pdf</html>" * 20)

    assert response.status_code == 415
    assert list(upload_dir.iterdir()) == []


def test_rejects_wrong_content_type_even_with_pdf_bytes(make_client: ClientFactory, cv_pdf: bytes) -> None:
    assert post(make_client(), cv_pdf, content_type="text/plain").status_code == 415


def test_rejects_pdf_over_5_mb(make_client: ClientFactory, upload_dir: Path) -> None:
    too_big = b"%PDF-1.7\n" + b"0" * (5 * 1024 * 1024)

    response = post(make_client(), too_big)

    assert response.status_code == 413
    assert list(upload_dir.iterdir()) == []


def test_accepts_pdf_of_exactly_5_mb(make_client: ClientFactory) -> None:
    exact = b"%PDF-1.7\n" + b"0" * (5 * 1024 * 1024 - 9)
    assert post(make_client(), exact).status_code == 202


def test_body_limit_is_enforced_while_reading_not_from_content_length(make_client: ClientFactory) -> None:
    client = make_client()
    chunks = (b"x" * 65536 for _ in range(MAX_BODY_BYTES // 65536 + 2))

    # A streamed body has no Content-Length; the limit still stops it.
    response = client.post(
        "/api/analyses",
        content=chunks,
        headers={"Content-Type": "multipart/form-data; boundary=xyz"},
    )

    assert response.status_code == 413


def test_lying_small_content_length_does_not_bypass_the_limit(make_client: ClientFactory) -> None:
    body = b"x" * (MAX_BODY_BYTES + 1)
    response = make_client().post(
        "/api/analyses",
        content=body,
        headers={"Content-Type": "multipart/form-data; boundary=xyz", "Content-Length": "10"},
    )
    assert response.status_code in {400, 413}


@pytest.mark.parametrize(("length", "status"), [(199, 422), (200, 202), (20_000, 202), (20_001, 422)])
def test_jd_length_limits(make_client: ClientFactory, cv_pdf: bytes, length: int, status: int) -> None:
    jd = ("Python " * 4000)[:length].ljust(length, "x")
    response = post(make_client(), cv_pdf, jd=jd)
    assert response.status_code == status
    if status == 422:
        assert "200-20000 characters" in response.json()["detail"]


def test_jd_whitespace_does_not_count(make_client: ClientFactory, cv_pdf: bytes) -> None:
    assert post(make_client(), cv_pdf, jd=" " * 500 + "short").status_code == 422


def test_missing_fields_are_422(make_client: ClientFactory, cv_pdf: bytes) -> None:
    client = make_client()
    assert client.post("/api/analyses", data={"jd": SAMPLE_JD}).status_code == 422
    assert (
        client.post("/api/analyses", files={"cv": ("cv.pdf", cv_pdf, "application/pdf")}).status_code == 422
    )


def test_rate_limit_is_5_per_ip_per_hour(make_client: ClientFactory, cv_pdf: bytes) -> None:
    client = make_client()
    for _ in range(5):
        assert post(client, cv_pdf).status_code == 202

    response = post(client, cv_pdf)

    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0
    assert "5 per hour" in response.json()["detail"]


def test_rejected_uploads_do_not_use_up_the_rate_limit(make_client: ClientFactory, cv_pdf: bytes) -> None:
    client = make_client()
    for _ in range(6):
        assert post(client, b"not a pdf").status_code == 415
    assert post(client, cv_pdf).status_code == 202


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("cv.pdf", "cv.pdf"),
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\x\\My CV (final).pdf", "My CV (final).pdf"),
        ("<script>alert(1)</script>.pdf", "script_.pdf"),
        ("", "cv.pdf"),
        (None, "cv.pdf"),
        ("...", "cv.pdf"),
    ],
)
def test_sanitize_filename(raw: str | None, clean: str) -> None:
    assert sanitize_filename(raw) == clean


def test_sanitize_filename_caps_length_and_keeps_extension() -> None:
    name = sanitize_filename("a" * 500 + ".pdf")
    assert len(name) <= 100
    assert name.endswith(".pdf")


def test_only_one_file_is_accepted(make_client: ClientFactory, cv_pdf: bytes, upload_dir: Path) -> None:
    files = [("cv", ("a.pdf", cv_pdf, "application/pdf")), ("cv", ("b.pdf", cv_pdf, "application/pdf"))]
    response = make_client().post("/api/analyses", files=files, data={"jd": SAMPLE_JD})
    assert response.status_code in {400, 413, 422}
    assert list(upload_dir.iterdir()) == []


def test_extra_form_fields_are_rejected(make_client: ClientFactory, cv_pdf: bytes) -> None:
    response = make_client().post(
        "/api/analyses",
        files={"cv": ("cv.pdf", cv_pdf, "application/pdf")},
        data={"jd": SAMPLE_JD, "score": "100"},
    )
    assert response.status_code in {400, 413, 422}


def test_oversized_jd_part_is_rejected_before_validation(make_client: ClientFactory, cv_pdf: bytes) -> None:
    response = post(make_client(), cv_pdf, jd="x" * 200_000)
    assert response.status_code in {400, 413, 422}


def test_content_type_parameters_are_allowed(make_client: ClientFactory, cv_pdf: bytes) -> None:
    assert post(make_client(), cv_pdf, content_type="application/pdf; name=cv.pdf").status_code == 202


def test_jd_nul_bytes_are_removed(make_client: ClientFactory, cv_pdf: bytes, engine: Engine) -> None:
    created = post(make_client(), cv_pdf, jd=SAMPLE_JD + "\x00\x00").json()
    with Session(engine) as session:
        analysis = session.get(Analysis, uuid.UUID(created["id"]))
        assert analysis is not None
        assert "\x00" not in analysis.jd_text
