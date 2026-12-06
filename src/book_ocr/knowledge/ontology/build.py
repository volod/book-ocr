"""Publish the source-grounded ontology of one run.

The ontology reads the resolved recovery output through the corpus projection, so it is rebuilt
from the current ledger, overlay, and reviewer decisions every time it is published: an edit that
touches a term or a definition is re-read before anything is written. A second publication of
the same run writes the same bytes.
"""

import json
import logging
from pathlib import Path

from book_ocr.contracts.ontology import BookOntology
from book_ocr.knowledge.ontology.assemble import assemble_ontology
from book_ocr.knowledge.ontology.claims import Claims
from book_ocr.knowledge.ontology.source import BookSource, book_source
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar, load_grammar
from book_ocr.recovery.publication.vault.constants import SECTION_CAP_FLOOR, SECTION_CHAR_CAP
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.publication.vault.names import book_slug
from book_ocr.recovery.publication.vault.types import BookLoad
from book_ocr.support.fsutil import atomic_write_text

_LOG = logging.getLogger(__name__)
ONTOLOGY_DIRNAME = "ontology"
ONTOLOGY_FILENAME = "ontology.json"


def build_ontology(
    run_dir: Path,
    *,
    section_cap: int = SECTION_CHAR_CAP,
    slug: str | None = None,
    reference_grammar: Path | None = None,
) -> BookOntology:
    """The ontology of ``run_dir``. Use the vault's section cap so the evidence anchors agree."""
    return ontology_from_source(load_source(run_dir, section_cap, slug, reference_grammar))


def load_source(
    run_dir: Path, section_cap: int, slug: str | None, reference_grammar: Path | None
) -> BookSource:
    if section_cap < SECTION_CAP_FLOOR:
        raise ValueError(f"section cap must be at least {SECTION_CAP_FLOOR}")
    loaded = load_book(run_dir)
    return book_source(
        loaded, section_cap, slug or book_slug(loaded.pdf.name), load_grammar(reference_grammar)
    )


def ontology_of(
    loaded: BookLoad, section_cap: int, slug: str, grammar: ReferenceGrammar
) -> BookOntology:
    """The ontology of a run already loaded for rendering."""
    return ontology_from_source(book_source(loaded, section_cap, slug, grammar))


def ontology_from_source(source: BookSource, claims: Claims | None = None) -> BookOntology:
    record = assemble_ontology(source, claims)
    _LOG.info("[book-ontology] %s", ontology_line(record))
    return record


def ontology_json(record: BookOntology) -> str:
    """The record as published: sorted keys, two-space indent, one trailing newline."""
    payload = record.model_dump(mode="json", exclude_none=True)
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write_ontology(record: BookOntology, path: Path) -> Path:
    """Write ``record`` atomically; an unchanged file is left untouched."""
    return write_record(ontology_json(record), path)


def write_record(text: str, path: Path) -> Path:
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, text)
    return path


def default_path(run_dir: Path) -> Path:
    return run_dir / ONTOLOGY_DIRNAME / ONTOLOGY_FILENAME


def ontology_line(record: BookOntology) -> str:
    """Counts only. No recovered text."""
    return (
        f"{len(record.concepts)} concept(s), "
        f"{sum(len(concept.aliases) for concept in record.concepts)} alias(es), "
        f"{len(record.relationships)} relationship(s), "
        f"{len(record.proposals)} proposal(s) in review"
    )
