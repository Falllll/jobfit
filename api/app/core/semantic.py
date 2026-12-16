"""Embedding similarity, for requirements the taxonomy cannot settle (M3). Pure: vectors come in
from the worker (Ollama, qwen3-embedding:0.6b), and this module only does the arithmetic.

Thresholds were calibrated on qwen3-embedding:0.6b with the query instruction below; the values
and the measurements behind them are in DECISIONS.md. They are model-specific: re-check them when
the embedding model changes.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.core.parsing import Line, ParsedDocument, heading_section

# Cosine (requirement query vs one CV line) at or above which the line proves the requirement.
MATCH_THRESHOLD = 0.60
# At or above this, but below MATCH_THRESHOLD, the line is related evidence: "partial".
PARTIAL_THRESHOLD = 0.50
# Whole-JD vs whole-CV cosine is mapped linearly from [FLOOR, CEIL] onto [0, 1] for the score.
DOCUMENT_SIMILARITY_FLOOR = 0.40
DOCUMENT_SIMILARITY_CEIL = 0.80

# qwen3-embedding is trained for asymmetric retrieval: queries carry an instruction, documents do not.
QUERY_INSTRUCTION = (
    "Instruct: Given a job requirement, retrieve lines of a CV that show the candidate meets it\nQuery: "
)
DOCUMENT_QUERY_INSTRUCTION = "Instruct: Given a job description, retrieve a CV that fits it\nQuery: "

MIN_LINE_CHARS = 12
_SKIP_SECTIONS = frozenset({"contact"})


@dataclass(frozen=True)
class SemanticInputs:
    """Vectors computed by the worker. Keys: requirement text, CV line id."""

    requirement_vectors: Mapping[str, Sequence[float]] = field(default_factory=dict)
    line_vectors: Mapping[str, Sequence[float]] = field(default_factory=dict)
    document_similarity: float | None = None  # raw cosine, whole JD vs whole CV


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def embeddable_lines(doc: ParsedDocument) -> list[Line]:
    """CV lines worth embedding: not headings, not contact details, not tiny fragments."""
    return [
        line
        for line in doc.lines
        if len(line.text) >= MIN_LINE_CHARS
        and heading_section(line.text) is None
        and line.section not in _SKIP_SECTIONS
    ]


def requirement_query(text: str) -> str:
    return f"{QUERY_INSTRUCTION}{text}"


def ranked_lines(
    vector: Sequence[float], line_vectors: Mapping[str, Sequence[float]]
) -> list[tuple[str, float]]:
    """(line id, cosine) best first; ties keep document order."""
    scored = [(line_id, cosine(vector, line_vector)) for line_id, line_vector in line_vectors.items()]
    return sorted(scored, key=lambda item: -item[1])


def scale_document_similarity(raw: float) -> float:
    span = DOCUMENT_SIMILARITY_CEIL - DOCUMENT_SIMILARITY_FLOOR
    return min(max((raw - DOCUMENT_SIMILARITY_FLOOR) / span, 0.0), 1.0)
