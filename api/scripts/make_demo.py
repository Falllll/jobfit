"""Produce data/demo_reports.json: three full reports of fictional CVs, made once with the real
local model and then served by GET /api/demo with no model running.

    python scripts/make_demo.py            # needs Ollama
    python scripts/make_demo.py --fake     # offline stand-in, only to test this script

Inputs are three of the fictional eval pairs (eval/pairs/). Nothing here is a real person.
"""

import argparse
import asyncio
import json
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.config import get_settings  # noqa: E402
from app.core.dates import YearMonth  # noqa: E402
from app.core.parsing import parse_pages  # noqa: E402
from app.core.report import build_report  # noqa: E402
from app.llm import LLMClient, OllamaClient  # noqa: E402
from app.llm.embeddings import semantic_inputs  # noqa: E402
from app.llm.jd_extraction import extract_requirements_llm  # noqa: E402
from app.llm.offline import OFFLINE_MODEL_NAME, OfflineLLM  # noqa: E402
from app.llm.writer import write_report  # noqa: E402
from app.routers.demo import DEMO_PATH  # noqa: E402
from app.taxonomy_loader import get_taxonomy  # noqa: E402

PAIRS_DIR = API_DIR / "eval" / "pairs"
DEMO_PAIRS = {
    "01_backend_python": "ari-testwell-cv.pdf",
    "02_frontend_react": "bea-fixture-cv.pdf",
    "06_mobile": "fen-mockwell-cv.pdf",
}
TODAY = YearMonth(2026, 12)
NOTE = "Demo reports of fictional CVs and job descriptions, computed once with the local model."


async def make_report(llm: LLMClient, model: str, name: str, filename: str) -> dict[str, object]:
    taxonomy = get_taxonomy()
    folder = PAIRS_DIR / name
    cv = (folder / "cv.txt").read_text(encoding="utf-8")
    jd = (folder / "jd.txt").read_text(encoding="utf-8")

    timings: dict[str, int] = {"parsing": 0}
    started = time.perf_counter()
    doc = parse_pages([cv])
    job, meta = await extract_requirements_llm(llm, jd, taxonomy)
    timings["extracting"] = round((time.perf_counter() - started) * 1000)
    mark = time.perf_counter()
    semantic, semantic_meta = await semantic_inputs(llm, doc, job, jd)
    report = build_report(doc, job, taxonomy, TODAY, {**meta, **semantic_meta}, semantic)
    timings["matching"] = round((time.perf_counter() - mark) * 1000)
    mark = time.perf_counter()
    report, writer_meta = await write_report(llm, report, doc, taxonomy)
    timings["writing"] = round((time.perf_counter() - mark) * 1000)
    timings["total"] = sum(timings.values())

    now = datetime.now(UTC).isoformat()
    return {
        "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"jobfit-demo/{name}")),
        "status": "done",
        "error": None,
        "jobTitle": job.job_title,
        "cvFilename": filename,
        "modelName": model,
        "createdAt": now,
        "finishedAt": now,
        "result": {
            "score": report.score,
            "breakdown": report.breakdown,
            "requirements": report.requirements,
            "experience": report.experience,
            "summary": report.summary,
            "suggestions": report.suggestions,
            "guardrailDrops": report.guardrail_drops,
            "timingsMs": timings,
            "warnings": report.warnings,
            "extraction": {**report.extraction, **writer_meta},
        },
    }


async def main_async(fake: bool, out: Path) -> None:
    settings = get_settings()
    llm: LLMClient
    if fake:
        llm, model = OfflineLLM(), OFFLINE_MODEL_NAME
    else:
        llm = OllamaClient(
            settings.ollama_host,
            settings.ollama_timeout_seconds,
            settings.ollama_chat_model,
            settings.ollama_embed_model,
        )
        model = settings.ollama_chat_model
    reports = []
    for name, filename in DEMO_PAIRS.items():
        reports.append(await make_report(llm, model, name, filename))
        print(f"{name}: score {reports[-1]['result']['score']}", flush=True)  # type: ignore[index]
    payload = {"note": NOTE, "generatedWith": model, "reports": reports}
    out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")  # noqa: ASYNC240
    print(f"wrote {out}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--out", type=Path, default=DEMO_PATH)
    args = parser.parse_args()
    asyncio.run(main_async(args.fake, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
