import asyncio
from pathlib import Path

import pytest
import yaml

from app.core.evaluation import LabelledRequirement, match_requirements, score_pair, similarity, totals
from app.llm.offline import OfflineLLM
from app.taxonomy_loader import get_taxonomy
from eval import run_eval

PAIRS = Path(run_eval.__file__).parent / "pairs"


def test_every_label_file_is_marked_as_draft_and_uses_known_skills() -> None:
    taxonomy = get_taxonomy()
    folders = sorted(p for p in PAIRS.iterdir() if p.is_dir())
    assert len(folders) == 10
    for folder in folders:
        labels = yaml.safe_load((folder / "labels.yaml").read_text(encoding="utf-8"))
        assert labels["status"] == "draft labels, not reviewed by owner"
        assert labels["reviewed"] is False
        assert all(taxonomy.canonical(skill) == skill for skill in labels["cv_skills"])
        assert all(r["kind"] in {"must", "nice"} for r in labels["requirements"])
        assert "(fictional)" in (folder / "cv.txt").read_text(encoding="utf-8")


def test_draft_warning_is_printed_until_the_owner_flips_the_flag(tmp_path: Path) -> None:
    assert run_eval.labels_reviewed() is False  # the repo ships unreviewed labels
    flag = tmp_path / "review.yaml"
    assert run_eval.labels_reviewed(flag) is False
    flag.write_text("reviewed_by_owner: true\n", encoding="utf-8")
    assert run_eval.labels_reviewed(flag) is True

    results = asyncio.run(run_eval.evaluate(OfflineLLM(), get_taxonomy()))
    total = totals([r.score for r in results])
    assert run_eval.render(results, total, "m", reviewed=False).startswith(run_eval.DRAFT_WARNING)
    assert run_eval.DRAFT_WARNING not in run_eval.render(results, total, "m", reviewed=True)


def test_offline_eval_runs_every_pair_without_a_model() -> None:
    results = asyncio.run(run_eval.evaluate(OfflineLLM(), get_taxonomy()))
    assert len(results) == 10
    assert all(r.method == "deterministic" for r in results)
    total = totals([r.score for r in results])
    # Guard rails for regressions in the deterministic path, not targets.
    assert total.skill_recall >= 0.9
    assert total.requirement_recall >= 0.75


def test_requirement_matching() -> None:
    taxonomy = get_taxonomy()
    assert similarity("Strong Python, ideally FastAPI", "Python", taxonomy) >= 1
    assert similarity("Clear bug reports", "Writing clear bug reports", taxonomy) > 0
    assert similarity("Fluent Japanese", "Kubernetes", taxonomy) == 0
    labelled = [LabelledRequirement("Python", "must"), LabelledRequirement("Kafka", "nice")]
    pairs = match_requirements(
        [("Kafka streaming", "nice"), ("Python 3", "must"), ("Go", "must")], labelled, taxonomy
    )
    assert pairs == [(0, 1), (1, 0)]


def test_score_pair_counts() -> None:
    score = score_pair(
        extracted=[("Python", "must"), ("Kafka", "must"), ("Rust", "nice")],
        labelled=[LabelledRequirement("Python", "must"), LabelledRequirement("Kafka", "nice")],
        years_extracted=3,
        years_labelled=3,
        skills_predicted=["Python", "Go"],
        skills_expected=["Python", "Docker"],
        taxonomy=get_taxonomy(),
    )
    assert (score.matched, score.extracted, score.labelled, score.kind_correct) == (2, 3, 2, 1)
    assert (score.skills_correct, score.skills_predicted, score.skills_expected) == (1, 2, 2)
    assert score.unmatched_extracted == ("Rust",)
    assert score.missed_skills == ("Docker",)
    assert score.years_correct is True


@pytest.mark.parametrize("pairs", [[]])
def test_totals_of_nothing_are_zero(pairs: list[object]) -> None:
    assert totals([]).requirement_precision == 0.0
