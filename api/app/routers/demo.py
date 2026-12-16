"""GET /api/demo: three precomputed reports of fictional CVs, served from a seed file.

Produced once with the real local model by scripts/make_demo.py. Needs neither the database nor
Ollama, so the demo works with the model switched off.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter

from app.routers.analyses import AnalysisOut
from app.schemas import CamelModel

DEMO_PATH = Path(__file__).resolve().parents[2] / "data" / "demo_reports.json"

router = APIRouter(prefix="/api", tags=["demo"])


class DemoOut(CamelModel):
    note: str
    reports: list[AnalysisOut]


@lru_cache
def load_demo(path: Path = DEMO_PATH) -> DemoOut:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return DemoOut.model_validate(
        {"note": data.get("note", ""), "reports": [{**r, "isDemo": True} for r in data.get("reports", [])]}
    )


@router.get("/demo", response_model=DemoOut)
def get_demo() -> DemoOut:
    return load_demo()
