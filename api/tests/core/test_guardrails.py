import json

import pytest

from app.core.guardrails import apply_guardrails, check_suggestion, evidence_json, summary_claims_score
from app.core.report import Suggestion
from app.taxonomy_loader import get_taxonomy
from tests.core.test_report import sample_report


def check(type_: str, text: str, *line_ids: str) -> str | None:
    doc, report = sample_report()
    return check_suggestion(Suggestion(type_, text, line_ids), doc, get_taxonomy(), report.matches)  # type: ignore[arg-type]


def test_highlight_citing_a_line_that_contains_the_skill_is_kept() -> None:
    assert check("highlight", "Lead with your FastAPI work.", "L7") is None
    assert check("highlight", "Put the Redis and Celery latency win first.", "L8") is None


def test_highlight_without_skills_but_with_a_real_line_is_kept() -> None:
    assert check("highlight", "Quantify the impact of this role.", "L11") is None


def test_highlight_naming_a_skill_the_cited_line_lacks_is_dropped() -> None:
    assert check("highlight", "Highlight your Kubernetes experience.", "L10") is not None
    assert check("highlight", "Lead with FastAPI.", "L10") is not None


def test_highlight_citing_an_unknown_line_is_dropped() -> None:
    assert check("highlight", "Lead with your FastAPI work.", "L99") is not None
    assert check("highlight", "Lead with your FastAPI work on L99.", "L7") is not None


def test_highlight_needs_a_line() -> None:
    assert check("highlight", "Lead with FastAPI.") is not None


def test_missing_item_for_a_missing_requirement_is_kept() -> None:
    assert check("missing", "Kubernetes is a must-have the CV does not show; learn it first.") is None
    assert check("missing", "Kafka and GraphQL are not shown.") is None


def test_missing_item_about_a_skill_the_cv_has_is_dropped() -> None:
    assert check("missing", "Add Python to your CV.") is not None


def test_missing_item_about_an_unrelated_skill_is_dropped() -> None:
    # Rust is not a requirement at all: telling the user it is missing is invented.
    assert check("missing", "You should add Rust.") is not None


def test_apply_counts_drops() -> None:
    doc, report = sample_report()
    result = apply_guardrails(
        [
            Suggestion("highlight", "Lead with FastAPI.", ("L7",)),
            Suggestion("highlight", "You are a Kubernetes expert.", ("L7",)),
            Suggestion("missing", "Kubernetes is missing.", ()),
            Suggestion("highlight", "See L42.", ("L42",)),
        ],
        doc,
        get_taxonomy(),
        report.matches,
    )
    assert [s.text for s in result.suggestions] == ["Lead with FastAPI.", "Kubernetes is missing."]
    assert result.drops == 2
    assert len(result.reasons) == 2


def test_evidence_json_holds_only_evidence_lines() -> None:
    _doc, report = sample_report()
    evidence = evidence_json(report.matches, report.experience, report.score)
    dumped = json.dumps(evidence)
    assert evidence["score"] == report.score
    assert "jordan.sample@example.com" not in dumped  # contact line is never evidence
    assert "Jordan Sample" not in dumped
    assert "BSc Computer Science" not in dumped
    kube = next(r for r in evidence["requirements"] if r["requirement"] == "Kubernetes")
    assert kube == {
        "requirement": "Kubernetes",
        "kind": "must",
        "status": "missing",
        "skills": ["Kubernetes"],
        "skillsFoundInCv": [],
        "evidence": [],
    }
    assert set(evidence["experience"]) == {"requiredYears", "foundYears", "meetsRequirement"}


@pytest.mark.parametrize(
    ("summary", "claims"),
    [
        ("A strong fit at 95/100.", True),
        ("You match 80% of the requirements.", True),
        ("You match 80 percent.", True),
        ("Scored 90 out of 100.", True),
        ("Strong Python and PostgreSQL; Kubernetes is the main gap.", False),
        ("Seven years of experience, above the four asked for.", False),
        ("You moved jobs to Celery and cut latency by 40%. Kubernetes is the main gap.", False),
        ("Strong backend CV. Overall fit is 85%.", True),
    ],
)
def test_summary_score_claims(summary: str, claims: bool) -> None:
    assert summary_claims_score(summary) is claims
