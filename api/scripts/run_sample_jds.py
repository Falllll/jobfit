"""Run the three fictional sample JDs through the M2 extraction with the REAL Ollama and print a
requirements table per JD plus cold-start and warm timings.

    .venv/Scripts/python scripts/run_sample_jds.py            (from api/)

The first JD is the cold start only if the chat model is not loaded: run `ollama stop <model>` first.
The CV is the fictional one from the tests (no real person)."""

import asyncio
import sys
import time
from datetime import date
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from app.config import get_settings  # noqa: E402
from app.core.dates import YearMonth  # noqa: E402
from app.core.parsing import parse_pages  # noqa: E402
from app.core.report import build_report  # noqa: E402
from app.llm import OllamaClient  # noqa: E402
from app.llm.jd_extraction import extract_requirements_llm  # noqa: E402
from app.taxonomy_loader import get_taxonomy  # noqa: E402
from tests.pdf_fixtures import FICTIONAL_CV_LINES  # noqa: E402

JDS = ["backend", "fullstack", "data_ml"]


async def main() -> None:
    settings = get_settings()
    llm = OllamaClient(
        settings.ollama_host,
        settings.ollama_timeout_seconds,
        settings.ollama_chat_model,
        settings.ollama_embed_model,
    )
    taxonomy = get_taxonomy()
    doc = parse_pages(["\n".join(FICTIONAL_CV_LINES)])
    today = date.today()
    print(f"model: {settings.ollama_chat_model}\n")
    timings: list[tuple[str, float]] = []
    for name in [*JDS, *JDS]:  # first pass includes the cold start; second pass is warm
        jd = (API_ROOT / "tests" / "fixtures" / "jds" / f"{name}.txt").read_text(encoding="utf-8")
        started = time.perf_counter()
        job, meta = await extract_requirements_llm(llm, jd, taxonomy)
        seconds = time.perf_counter() - started
        timings.append((name, seconds))
        if len(timings) > len(JDS):
            continue
        report = build_report(doc, job, taxonomy, YearMonth(today.year, today.month), meta)
        print(
            f"### {name} — {job.job_title!r}, method={job.method}, required_years={job.required_years}, "
            f"meta={meta}, score={report.score}, {seconds:.1f}s"
        )
        print("| Requirement | Kind | Status | Skills (taxonomy) |")
        print("|---|---|---|---|")
        for row in report.requirements:
            skills = ", ".join(row["skills"]) or "—"
            print(f"| {row['text']} | {row['kind']} | {row['status']} | {skills} |")
        print()
    print("| Run | JD | Extraction seconds |")
    print("|---|---|---|")
    for index, (name, seconds) in enumerate(timings):
        label = "cold" if index == 0 else ("warm (1st pass)" if index < len(JDS) else "warm (2nd pass)")
        print(f"| {label} | {name} | {seconds:.1f} |")


if __name__ == "__main__":
    asyncio.run(main())
