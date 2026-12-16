"""Thin adapter: PDF file -> page texts. All interpretation happens in app/core/parsing.py."""

import logging
from pathlib import Path

import pdfplumber

# pdfminer logs page content at DEBUG; CV text must never reach a log, whatever the root level.
for _name in ("pdfminer", "pdfplumber"):
    logging.getLogger(_name).setLevel(logging.WARNING)

# A CV longer than this is not a CV; reading more pages only costs CPU.
MAX_PAGES = 10

UNREADABLE_MESSAGE = "We could not read this PDF. It may be damaged or password-protected."


class PdfReadError(Exception):
    def __init__(self) -> None:
        super().__init__(UNREADABLE_MESSAGE)


def extract_pages(path: Path, max_pages: int = MAX_PAGES) -> list[str]:
    """Text of each page in reading order (pdfplumber keeps line order better than plain extraction)."""
    try:
        with pdfplumber.open(path) as pdf:
            return [page.extract_text() or "" for page in pdf.pages[:max_pages]]
    except Exception as exc:  # pdfminer raises many unrelated types for broken files
        raise PdfReadError from exc
