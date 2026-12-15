from sqlalchemy import Engine, inspect, text
from sqlalchemy.orm import Session

from app.db.models import Analysis, AnalysisResult, Job


def test_migrations_create_every_table(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names())

    assert {"analyses", "analysis_results", "eval_runs", "jobs"} <= tables


def test_deleting_an_analysis_cascades_to_its_result(engine: Engine) -> None:
    with Session(engine) as session:
        analysis = Analysis(delete_token_hash="0" * 64, cv_filename="cv.pdf", jd_text="Backend engineer")
        session.add(analysis)
        session.flush()
        session.add(
            AnalysisResult(
                analysis_id=analysis.id,
                score=72,
                breakdown={},
                requirements=[],
                experience={},
                summary="",
                suggestions=[],
                timings_ms={},
            )
        )
        session.commit()

        session.execute(text("delete from analyses"))
        session.commit()

        assert session.query(AnalysisResult).count() == 0


def test_new_jobs_are_pending_with_one_retry(engine: Engine) -> None:
    with Session(engine) as session:
        job = Job(kind="run_analysis", payload={"analysis_id": "x"})
        session.add(job)
        session.commit()

        assert job.status == "pending"
        assert job.attempts == 0
        assert job.max_attempts == 2
