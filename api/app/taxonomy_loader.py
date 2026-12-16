"""Thin adapter: data/skills.yaml -> core Taxonomy."""

from functools import lru_cache
from pathlib import Path

import yaml

from app.core.taxonomy import Taxonomy, TaxonomyError

DEFAULT_SKILLS_PATH = Path(__file__).resolve().parents[1] / "data" / "skills.yaml"


def load_taxonomy_file(path: Path) -> Taxonomy:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise TaxonomyError(f"{path} must contain a list of skills")
    return Taxonomy.from_data(data)


@lru_cache
def get_taxonomy() -> Taxonomy:
    return load_taxonomy_file(DEFAULT_SKILLS_PATH)
