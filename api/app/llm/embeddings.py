"""Step 4 support: one batched embedding call per analysis (requirements, CV lines, whole JD, whole CV).
The arithmetic and thresholds live in app/core/semantic.py."""

from typing import Any

from app.core.extraction import JobRequirements
from app.core.parsing import ParsedDocument
from app.core.semantic import (
    DOCUMENT_QUERY_INSTRUCTION,
    SemanticInputs,
    cosine,
    embeddable_lines,
    requirement_query,
)
from app.llm.client import LLMClient, LLMError

# The whole-document embedding only needs the gist; this keeps one request small.
MAX_DOCUMENT_CHARS = 12_000


async def semantic_inputs(
    llm: LLMClient, doc: ParsedDocument, job: JobRequirements, jd_text: str
) -> tuple[SemanticInputs | None, dict[str, Any]]:
    """Vectors for matching and the semantic score. LLMUnavailableError propagates (job retry);
    an Ollama error leaves semantic matching out of this one analysis, and says so."""
    requirement_texts = list(dict.fromkeys(r.text for r in job.requirements))
    lines = embeddable_lines(doc)
    cv_text = "\n".join(line.text for line in doc.lines)[:MAX_DOCUMENT_CHARS]
    texts = [
        *(requirement_query(text) for text in requirement_texts),
        *(line.text for line in lines),
        f"{DOCUMENT_QUERY_INSTRUCTION}{jd_text[:MAX_DOCUMENT_CHARS]}",
        cv_text,
    ]
    try:
        vectors = await llm.embed(texts)
    except LLMError:
        return None, {"embeddings": "failed"}

    n_req, n_lines = len(requirement_texts), len(lines)
    inputs = SemanticInputs(
        requirement_vectors=dict(zip(requirement_texts, vectors[:n_req], strict=True)),
        line_vectors={
            line.id: vector for line, vector in zip(lines, vectors[n_req : n_req + n_lines], strict=True)
        },
        document_similarity=cosine(vectors[-2], vectors[-1]),
    )
    return inputs, {"embeddings": "ok", "embeddedLines": n_lines}
