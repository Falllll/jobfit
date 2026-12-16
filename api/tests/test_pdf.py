from pathlib import Path

import pytest

from app.core.parsing import WARNING_INTERLEAVED_DATES, NoTextLayerError, parse_pages
from app.pdf import PdfReadError, extract_pages
from tests.pdf_fixtures import (
    FICTIONAL_CV_LINES,
    write_image_only_pdf,
    write_text_cv,
    write_two_column_cv,
)


def test_text_cv_keeps_line_order(tmp_path: Path) -> None:
    doc = parse_pages(extract_pages(write_text_cv(tmp_path / "cv.pdf")))

    assert [line.text for line in doc.lines] == FICTIONAL_CV_LINES
    assert doc.warnings == ()


def test_two_column_cv_is_flagged(tmp_path: Path) -> None:
    doc = parse_pages(extract_pages(write_two_column_cv(tmp_path / "cv.pdf")))
    assert WARNING_INTERLEAVED_DATES in doc.warnings


def test_image_only_pdf_has_no_text_layer(tmp_path: Path) -> None:
    pages = extract_pages(write_image_only_pdf(tmp_path / "scan.pdf"))
    with pytest.raises(NoTextLayerError, match="text-based PDF"):
        parse_pages(pages)


def test_broken_pdf_is_a_readable_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.7\nthis is not really a pdf")
    with pytest.raises(PdfReadError, match="could not read"):
        extract_pages(path)
