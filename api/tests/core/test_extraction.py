import pytest

from app.core.dates import YearMonth
from app.core.extraction import (
    extract_cv,
    extract_jd_deterministic,
    required_years,
    requirement_for,
    requirements_from_items,
)
from app.core.parsing import parse_pages
from app.core.taxonomy import Taxonomy
from app.taxonomy_loader import get_taxonomy
from tests.pdf_fixtures import FICTIONAL_CV_LINES, SAMPLE_JD

TODAY = YearMonth(2026, 12)


@pytest.fixture(scope="module")
def taxonomy() -> Taxonomy:
    return get_taxonomy()


def kinds(jd: str, taxonomy: Taxonomy) -> dict[str, str]:
    return {r.text: r.kind for r in extract_jd_deterministic(jd, taxonomy).requirements}


def test_sample_jd_must_and_nice(taxonomy: Taxonomy) -> None:
    job = extract_jd_deterministic(SAMPLE_JD, taxonomy)

    assert kinds(SAMPLE_JD, taxonomy) == {
        "Python": "must",
        "FastAPI": "must",
        "PostgreSQL": "must",
        "Redis": "must",
        "Docker": "must",
        "Kubernetes": "must",
        "Kafka": "nice",
        "AWS": "nice",
        "GraphQL": "nice",
    }
    assert job.required_years == 4
    assert job.method == "deterministic"
    assert job.job_title is None
    assert all(r.skills == (r.text,) for r in job.requirements)


@pytest.mark.parametrize("heading", ["Nice to have:", "Preferred qualifications", "Bonus points", "Pluses:"])
def test_nice_headings(taxonomy: Taxonomy, heading: str) -> None:
    jd = f"Requirements:\n- Python\n{heading}\n- Terraform\n"
    assert kinds(jd, taxonomy) == {"Python": "must", "Terraform": "nice"}


def test_inline_remarks_make_one_line_nice(taxonomy: Taxonomy) -> None:
    jd = "What you need:\n- Go and gRPC\n- Rust is a plus\n- Kafka experience preferred\n- SQL\n"
    assert kinds(jd, taxonomy) == {
        "Go": "must",
        "gRPC": "must",
        "Rust": "nice",
        "Kafka": "nice",
        "SQL": "must",
    }


def test_bare_plus_inline_does_not_make_nice(taxonomy: Taxonomy) -> None:
    assert kinds("Requirements:\n- You know Python plus SQL well.\n", taxonomy) == {
        "Python": "must",
        "SQL": "must",
    }


def test_a_must_heading_after_a_nice_one_resets(taxonomy: Taxonomy) -> None:
    jd = "Nice to have:\n- Docker\nResponsibilities:\n- Write Python services\n"
    assert kinds(jd, taxonomy) == {"Docker": "nice", "Python": "must"}


def test_skill_both_must_and_nice_counts_as_must(taxonomy: Taxonomy) -> None:
    jd = "Nice to have:\n- AWS\nRequirements:\n- AWS and Python\n"
    assert kinds(jd, taxonomy) == {"AWS": "must", "Python": "must"}


@pytest.mark.parametrize(
    ("text", "years"),
    [
        ("3+ years of Python", 3),
        ("at least 5 years of experience", 5),
        ("minimum of 2 years", 2),
        ("2-4 years in backend", 2),
        ("3 to 5 years", 3),
        ("five years of experience", 5),
        ("3+ years Python, 6+ years overall", 6),
        ("1 year of Go", 1),
        ("no years mentioned", None),
        ("founded 100 years ago, 40 years old company", None),
    ],
)
def test_required_years(text: str, years: int | None) -> None:
    assert required_years(text) == years


def test_requirement_for_finds_skills_and_alternatives(taxonomy: Taxonomy) -> None:
    either = requirement_for("Experience with PostgreSQL or MySQL", "must", taxonomy)
    both = requirement_for("Python and Django", "must", taxonomy)
    none = requirement_for("Strong communication skills", "nice", taxonomy)

    assert either.skills == ("PostgreSQL", "MySQL")
    assert either.any_of
    assert both.skills == ("Python", "Django")
    assert not both.any_of
    assert none.skills == ()


def test_requirements_from_items_dedupes_and_must_wins(taxonomy: Taxonomy) -> None:
    items = [("Python", "nice"), ("  python ", "must"), ("", "must"), ("Docker", "nice")]
    result = requirements_from_items(items, taxonomy)  # type: ignore[arg-type]
    assert [(r.text, r.kind) for r in result] == [("python", "must"), ("Docker", "nice")]


def test_cv_facts(taxonomy: Taxonomy) -> None:
    doc = parse_pages(["\n".join(FICTIONAL_CV_LINES)])
    cv = extract_cv(doc, taxonomy, TODAY)

    assert cv.skill_lines["PostgreSQL"] == ("L7", "L17")
    assert cv.skill_lines["Python"] == ("L4", "L17")
    assert "Kubernetes" not in cv.skill_lines
    # Experience entries only (the education dates do not count).
    assert [(e.line_id, e.start.iso(), e.end.iso(), e.is_open) for e in cv.entries] == [
        ("L6", "2023-11", "2026-12", True),
        ("L9", "2021-03", "2023-10", False),
        ("L12", "2019-01", "2020-12", False),
    ]
    assert cv.total_months == 38 + 32 + 24
    assert cv.years == 7.8


def test_cv_without_headings_still_counts_dates_but_not_education(taxonomy: Taxonomy) -> None:
    doc = parse_pages(["Engineer at Example Co, 2020 - 2022, building Python services for clients"])
    assert extract_cv(doc, taxonomy, TODAY).total_months == 24
