"""Evaluate requirement extraction and CV skill detection on the fictional pairs in eval/pairs/.

    python eval/run_eval.py            # real Ollama (OLLAMA_* settings), saves an eval_runs row
    python eval/run_eval.py --fake     # no model (CI): deterministic extraction, offline embeddings
    python eval/run_eval.py --no-save  # print only

Run from the api/ directory. Each pair runs the analysis pipeline (extraction, embeddings,
matching, writing) as the worker does, minus the PDF step: the CVs are plain text.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.config import get_settings  # noqa: E402
from app.core.dates import YearMonth  # noqa: E402
from app.core.evaluation import LabelledRequirement, PairScore, Totals, score_pair, totals  # noqa: E402
from app.core.extraction import extract_cv  # noqa: E402
from app.core.parsing import parse_pages  # noqa: E402
from app.core.report import build_report  # noqa: E402
from app.core.taxonomy import Taxonomy  # noqa: E402
from app.db.models import EvalRun  # noqa: E402
from app.llm import LLMClient, OllamaClient  # noqa: E402
from app.llm.embeddings import semantic_inputs  # noqa: E402
from app.llm.jd_extraction import extract_requirements_llm  # noqa: E402
from app.llm.offline import OFFLINE_MODEL_NAME, OfflineLLM  # noqa: E402
from app.llm.writer import write_report  # noqa: E402
from app.taxonomy_loader import get_taxonomy  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
PAIRS_DIR = EVAL_DIR / "pairs"
REVIEW_FILE = EVAL_DIR / "review.yaml"
TODAY = YearMonth(2026, 12)  # fixed, so years in the labels stay right
DRAFT_WARNING = (
    "WARNING: draft labels, not reviewed by owner. The expected requirements and skills were written "
    "by Claude, not hand-labelled. Treat these numbers as a smoke test until the owner reviews the "
    "labels and sets reviewed_by_owner: true in eval/review.yaml."
)


@dataclass(frozen=True)
class PairResult:
    name: str
    score: PairScore
    seconds: float
    method: str


def labels_reviewed(review_file: Path = REVIEW_FILE) -> bool:
    if not review_file.exists():
        return False
    data = yaml.safe_load(review_file.read_text(encoding="utf-8")) or {}
    return data.get("reviewed_by_owner") is True


def load_pairs(pairs_dir: Path = PAIRS_DIR) -> list[tuple[str, str, str, dict[str, Any]]]:
    pairs = []
    for folder in sorted(p for p in pairs_dir.iterdir() if p.is_dir()):
        labels = yaml.safe_load((folder / "labels.yaml").read_text(encoding="utf-8"))
        pairs.append(
            (
                folder.name,
                (folder / "cv.txt").read_text(encoding="utf-8"),
                (folder / "jd.txt").read_text(encoding="utf-8"),
                labels,
            )
        )
    return pairs


async def run_pair(
    llm: LLMClient, taxonomy: Taxonomy, name: str, cv: str, jd: str, labels: dict[str, Any]
) -> PairResult:
    started = time.perf_counter()
    doc = parse_pages([cv])
    job, meta = await extract_requirements_llm(llm, jd, taxonomy)
    semantic, _ = await semantic_inputs(llm, doc, job, jd)
    report = build_report(doc, job, taxonomy, TODAY, meta, semantic)
    await write_report(llm, report, doc, taxonomy)
    seconds = time.perf_counter() - started

    cv_facts = extract_cv(doc, taxonomy, TODAY)
    score = score_pair(
        extracted=[(r.text, r.kind) for r in job.requirements],
        labelled=[LabelledRequirement(r["text"], r["kind"]) for r in labels["requirements"]],
        years_extracted=job.required_years,
        years_labelled=labels.get("required_years"),
        skills_predicted=list(cv_facts.skill_lines),
        skills_expected=labels["cv_skills"],
        taxonomy=taxonomy,
    )
    return PairResult(name, score, seconds, job.method)


async def evaluate(llm: LLMClient, taxonomy: Taxonomy, pairs_dir: Path = PAIRS_DIR) -> list[PairResult]:
    results = []
    for name, cv, jd, labels in load_pairs(pairs_dir):
        results.append(await run_pair(llm, taxonomy, name, cv, jd, labels))
        print(f"  {name}: {results[-1].seconds:.1f}s ({results[-1].method})", file=sys.stderr, flush=True)
    return results


def pct(value: float) -> str:
    return f"{value:.2f}"


def render(results: list[PairResult], total: Totals, model: str, reviewed: bool) -> str:
    out: list[str] = []
    if not reviewed:
        out += [DRAFT_WARNING, ""]
    out += [
        f"Model: {model}",
        "",
        "| Pair | Extraction | Req P | Req R | Kind ok | Skill P | Skill R | Years ok | Seconds |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        s = r.score
        out.append(
            f"| {r.name} | {r.method} | {s.matched}/{s.extracted} | {s.matched}/{s.labelled} | "
            f"{s.kind_correct}/{s.matched} | {s.skills_correct}/{s.skills_predicted} | "
            f"{s.skills_correct}/{s.skills_expected} | {'yes' if s.years_correct else 'no'} | "
            f"{r.seconds:.1f} |"
        )
    avg = sum(r.seconds for r in results) / len(results) if results else 0.0
    out.append(
        f"| **all {len(results)}** | | **{pct(total.requirement_precision)}** | "
        f"**{pct(total.requirement_recall)}** | {pct(total.kind_accuracy)} | "
        f"**{pct(total.skill_precision)}** | "
        f"**{pct(total.skill_recall)}** | {pct(total.years_accuracy)} | **{avg:.1f} avg** |"
    )
    out += ["", "Misses (labelled requirement not extracted) and extras (extracted, not labelled):"]
    for r in results:
        if r.score.unmatched_labelled or r.score.unmatched_extracted:
            missed, extra = list(r.score.unmatched_labelled), list(r.score.unmatched_extracted)
            out.append(f"- {r.name}: missed {missed}; extra {extra}")
    out += ["", "Skills missed / extra:"]
    for r in results:
        if r.score.missed_skills or r.score.extra_skills:
            out.append(
                f"- {r.name}: missed {list(r.score.missed_skills)}; extra {list(r.score.extra_skills)}"
            )
    return "\n".join(out)


def save_run(results: list[PairResult], total: Totals, model: str) -> EvalRun:
    from app.db.session import get_session_factory

    avg = sum(r.seconds for r in results) / len(results) if results else 0.0
    run = EvalRun(
        model_name=model,
        pairs=len(results),
        requirement_precision=Decimal(f"{total.requirement_precision:.3f}"),
        requirement_recall=Decimal(f"{total.requirement_recall:.3f}"),
        skill_precision=Decimal(f"{total.skill_precision:.3f}"),
        skill_recall=Decimal(f"{total.skill_recall:.3f}"),
        avg_seconds=Decimal(f"{avg:.2f}"),
    )
    with get_session_factory()() as session:
        session.add(run)
        session.commit()
    return run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--fake", action="store_true", help="no model: deterministic extraction (CI)")
    parser.add_argument("--no-save", action="store_true", help="do not write an eval_runs row")
    args = parser.parse_args(argv)

    settings = get_settings()
    llm: LLMClient
    if args.fake or settings.llm_backend == "fake":
        llm, model = OfflineLLM(), OFFLINE_MODEL_NAME
    else:
        llm = OllamaClient(
            settings.ollama_host,
            settings.ollama_timeout_seconds,
            settings.ollama_chat_model,
            settings.ollama_embed_model,
        )
        model = f"{settings.ollama_chat_model} + {settings.ollama_embed_model}"

    results = asyncio.run(evaluate(llm, get_taxonomy()))
    total = totals([r.score for r in results])
    print(render(results, total, model, labels_reviewed()))
    if not args.no_save:
        run = save_run(results, total, model)
        print(f"\nSaved eval_runs row {run.id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
