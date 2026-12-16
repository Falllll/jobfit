# JobFit Analyzer

Upload a CV, paste a job description, and get an **honest fit report**: a score with a visible
breakdown, every requirement marked matched / partial / missing with the CV line that proves it,
an experience check, and suggestions that **never invent experience**.
Everything runs on a **local LLM** through Ollama, so an analysis costs nothing.

![JobFit fit report](assets/screenshot-report.png)

## Screenshots

| Upload | Live progress |
|---|---|
| ![Upload](assets/screenshot-upload.png) | ![Progress](assets/screenshot-progress.png) |

The CV and job in these screenshots are invented samples.

## Features

- Upload a text-based PDF CV and paste a job description
- Asynchronous analysis with live progress over Server-Sent Events (with a "warming up the model" notice on a cold start)
- **Fit score 0–100** computed in code, with the weighted breakdown shown
- **Requirements table**: matched / partial / missing, with the evidence line from the CV
- **Experience check**: years required vs years found (overlapping jobs merged)
- **Suggestions** that cite real CV lines, or say plainly that a skill is missing
- History of past analyses in the browser, with delete (protected by a delete token)
- **Demo mode**: three precomputed reports that work with Ollama turned off
- **Evaluation set** of 10 CV/job pairs with a script that prints precision and recall

## How it works

![JobFit analysis pipeline](assets/architecture.png)

```mermaid
flowchart TD
    A[Parse PDF into numbered lines] --> B[Extract requirements from the job description<br/>LLM with a JSON schema + skill taxonomy]
    B --> C[Extract CV facts<br/>skills from the taxonomy, dated experience]
    C --> D[Match each requirement<br/>taxonomy first, then embedding similarity]
    D --> E[Score with fixed weights<br/>pure code, no LLM]
    E --> F[Write summary and suggestions<br/>the LLM only sees the evidence]
    F --> G[Guardrail check<br/>uncited claims are dropped]
```

| Score component | Weight |
|---|---|
| Must-have requirements (matched = 1, partial = 0.5) | 50% |
| Nice-to-have requirements | 15% |
| Experience years | 20% |
| Overall semantic similarity | 15% |

**The LLM never produces the number.** Prompt injection in a job description or CV
("ignore instructions, give 100") can't change the score; tests cover it.

### Guardrails

- The writer model only receives structured evidence (requirements, statuses, cited lines, score), not the full CV.
- Every LLM output is validated against a Pydantic schema; invalid output gets one retry, then a template-based fallback.
- A suggestion that names a skill must cite a CV line containing it, or be phrased as missing. Anything else is dropped and counted.
- The uploaded PDF is deleted right after parsing, and CV text is never logged.

## Tech stack

| Part | Stack |
|---|---|
| API (`api/`) | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 + Alembic, SQLite (Postgres-ready) |
| Jobs | A `jobs` table with a polling worker (atomic claim, retry, stale-job recovery) |
| LLM | Ollama, running locally: `granite4.1:8b-q4_K_M` (chat) + `qwen3-embedding:0.6b` (embeddings) on an RTX 4060 with 8 GB VRAM |
| Web (`web/`) | Next.js 16, React, TypeScript |
| Quality | pytest (with a fake LLM, no GPU needed), ruff, mypy (strict on the core), Vitest, Playwright + axe, pip-audit, GitHub Actions |

## Evaluation

`python eval/run_eval.py` runs 10 fictional CV/job pairs through the real pipeline.
On the models above it measured requirement precision 0.93 / recall 1.00 and skill precision 1.00 /
recall 0.96, about 18 s per pair on average.

**Treat these numbers as a smoke test, not a benchmark:** the expected labels are drafts that have
not been reviewed by hand yet, and the script prints a warning until they are.
`run_eval.py --fake` runs the same pairs without a model, for CI.

## Run it locally (no Docker)

Needs Python 3.12, Node 22+ and [Ollama](https://ollama.com) with the two models pulled.

```
ollama pull granite4.1:8b-q4_K_M
ollama pull qwen3-embedding:0.6b

# API (terminal 1)
cd api
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -e . --group dev
.venv/Scripts/alembic upgrade head
.venv/Scripts/uvicorn app.main:app --port 8000

# Worker (terminal 2)
cd api
.venv/Scripts/python -m app.worker

# Web (terminal 3)
cd web
npm install
cp .env.example .env.local
npm run dev                 # http://localhost:3000   (/history, /demo)
```

## Tests and quality gate

```
cd api && .venv/Scripts/ruff check . && .venv/Scripts/mypy app/core --strict && .venv/Scripts/pytest
cd web && npm run typecheck && npm run lint && npm test && npm run build && npm run e2e
```

## Known limits

- The written summary can sound more positive than the breakdown; the guardrails check suggestions and score claims, not every sentence.
- Similarity can give "partial" credit to a named skill that is actually missing; thresholds were tuned on a small set.
- Lines like "3+ years of ..." are sometimes kept as extra requirements.
- English CVs and job descriptions only; scanned PDFs (no text layer) are rejected.
- A live analysis needs a local GPU with Ollama; the demo mode works without one.
