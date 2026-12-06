"""Build and publish term candidates through the same projection as the ontology."""

import json
from pathlib import Path

from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.candidates.config import CandidateConfig
from book_ocr.knowledge.core.candidates.extract import collect_candidates
from book_ocr.knowledge.core.contracts.term_candidates import BookTermCandidates
from book_ocr.knowledge.ontology.build import load_source
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP
from book_ocr.support.fsutil import write_record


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
    return collect_candidates(source, config or CandidateConfig(), apparatus_claims(source))


def term_candidates_json(record: BookTermCandidates) -> str:
    return json.dumps(record.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"


def write_term_candidates(record: BookTermCandidates, path: Path) -> Path:
    return write_record(term_candidates_json(record), path)
