from app.core.dates import YearMonth
from app.core.extraction import extract_jd_deterministic
from app.core.parsing import parse_pages
from app.core.report import build_report
from app.taxonomy_loader import get_taxonomy
from tests.pdf_fixtures import FICTIONAL_CV_LINES, SAMPLE_JD

TODAY = YearMonth(2026, 12)


def sample_report():  # type: ignore[no-untyped-def]
    taxonomy = get_taxonomy()
    doc = parse_pages(["\n".join(FICTIONAL_CV_LINES)])
    return doc, build_report(doc, extract_jd_deterministic(SAMPLE_JD, taxonomy), taxonomy, TODAY)


def test_report_end_to_end_on_the_fictional_cv() -> None:
    _, report = sample_report()

    statuses = {r["text"]: r["status"] for r in report.requirements}
    assert statuses["Kubernetes"] == "missing"
    assert statuses["FastAPI"] == "matched"
    assert report.score == 78
    assert report.guardrail_drops == 0
    assert report.extraction == {"method": "deterministic"}
    assert report.experience["requiredYears"] == 4
    assert report.experience["foundYears"] == 7.8
    assert report.experience["meetsRequirement"] is True
    semantic = report.breakdown["components"]["semantic"]
    assert semantic["available"] is False
    assert semantic["value"] is None
    assert report.breakdown["availableWeight"] == 85


def test_highlights_only_for_matched_requirements_and_cite_real_lines() -> None:
    doc, report = sample_report()
    matched = {r["text"] for r in report.requirements if r["status"] == "matched"}
    real_ids = {line.id for line in doc.lines}

    highlights = [s for s in report.suggestions if s["type"] == "highlight"]
    assert highlights
    for suggestion in highlights:
        assert suggestion["lineIds"]
        assert set(suggestion["lineIds"]) <= real_ids
        assert any(text in suggestion["text"] for text in matched)


def test_missing_only_for_missing_must_haves() -> None:
    _, report = sample_report()
    missing = [s for s in report.suggestions if s["type"] == "missing"]
    assert [s["text"].split(":")[1].split(".")[0].strip() for s in missing] == ["Kubernetes"]
    assert all(s["lineIds"] == [] for s in missing)


def test_summary_is_honest_about_semantic() -> None:
    _, report = sample_report()
    assert "78/100" in report.summary
    assert "5 of 6 must-have" in report.summary
    assert "Semantic similarity is not part of this score yet." in report.summary
