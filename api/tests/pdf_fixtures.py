"""Generated test PDFs. Every person, company and school here is fictional; no real CV is ever
stored in the repo. PDFs are written at test time (nothing binary is committed)."""

import io
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw

FICTIONAL_CV_LINES = [
    "Jordan Sample",
    "Backend Engineer - jordan.sample@example.com",
    "Summary",
    "Backend engineer who builds reliable Python services.",
    "Experience",
    "Senior Backend Engineer, Northwind Analytics, Nov 2023 - Present",
    "- Built REST APIs with FastAPI and PostgreSQL serving two million requests a day.",
    "- Moved background jobs to Celery and Redis and cut p95 latency by 40%.",
    "Backend Developer, Contoso Labs, 03/2021 - 10/2023",
    "- Wrote Django services and Docker-based CI/CD pipelines on GitHub Actions.",
    "- Introduced pytest and code reviews for the team.",
    "Junior Developer, Fabrikam Studio, 2019 - 2021",
    "- Maintained a Node.js and JavaScript dashboard.",
    "Education",
    "BSc Computer Science, Example University, 2015 - 2019",
    "Skills",
    "Python, FastAPI, Django, PostgreSQL, Redis, Docker, Git, Linux, AWS",
]

SAMPLE_JD = """Backend Engineer at Lumen Freight (a fictional company)

We move parcels across the region and need a backend engineer for our routing platform.

Requirements:
- 4+ years of professional backend experience
- Strong Python and FastAPI
- PostgreSQL and Redis in production
- Docker and Kubernetes

Nice to have:
- Kafka is a plus
- AWS
- GraphQL
"""


def _pdf() -> FPDF:
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    return pdf


def write_text_cv(path: Path, lines: list[str] | None = None) -> Path:
    pdf = _pdf()
    for line in lines or FICTIONAL_CV_LINES:
        pdf.cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))
    return path


def write_two_column_cv(path: Path) -> Path:
    """Jobs on the left, side projects on the right, each with dates on the same rows: plain text
    extraction merges both columns into one line, the classic two-column problem."""
    left = [
        "Experience",
        "Data Engineer, Example Rail 2022 - Present",
        "Built Airflow pipelines in Python.",
        "Analyst, Sample Bank 2019 - 2022",
        "SQL reports and Tableau dashboards.",
    ]
    right = [
        "Projects",
        "Open data portal 2020 - 2021",
        "Spark jobs on AWS.",
        "Volunteer site 2018 - 2019",
        "React front end.",
    ]
    pdf = _pdf()
    y = 20.0
    for left_text, right_text in zip(left, right, strict=True):
        pdf.text(15, y, left_text)
        pdf.text(110, y, right_text)
        y += 7
    pdf.output(str(path))
    return path


def write_image_only_pdf(path: Path) -> Path:
    """A 'scanned' page: one embedded picture, no text layer."""
    image = Image.new("RGB", (600, 800), "white")
    draw = ImageDraw.Draw(image)
    for row in range(40, 760, 30):
        draw.rectangle((40, row, 40 + (row * 7) % 480 + 60, row + 12), fill="black")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    pdf = FPDF(format="A4")
    pdf.add_page()
    pdf.image(buffer, x=10, y=10, w=190)
    pdf.output(str(path))
    return path


def pdf_bytes(writer: object, tmp_path: Path, name: str = "cv.pdf") -> bytes:
    path = tmp_path / name
    writer(path)  # type: ignore[operator]
    return path.read_bytes()
