"""Build and publish term candidates through the same projection as the ontology."""

import json
from pathlib import Path

from book_ocr.contracts.term_candidates import BookTermCandidates
from book_ocr.knowledge.candidates.config import CandidateConfig
from book_ocr.knowledge.candidates.extract import collect_candidates
from book_ocr.knowledge.ontology.build import ONTOLOGY_DIRNAME, load_source, write_record
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP

CANDIDATES_RELATIVE = f"{ONTOLOGY_DIRNAME}/term-candidates.json"


def build_term_candidates(
    run_dir: Path,
    *,
    config: CandidateConfig | None = None,
    section_cap: int = SECTION_CHAR_CAP,
    slug: str | None = None,
    reference_grammar: Path | None = None,
) -> BookTermCandidates:
    """Build review candidates from the current resolved ledger and section structure."""
    source = load_source(run_dir, section_cap, slug, reference_grammar)
    return collect_candidates(source, config or CandidateConfig())


def term_candidates_json(record: BookTermCandidates) -> str:
    return json.dumps(record.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def write_term_candidates(record: BookTermCandidates, path: Path) -> Path:
    return write_record(term_candidates_json(record), path)
