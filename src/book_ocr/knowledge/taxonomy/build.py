"""Register local taxonomy inputs and rebuild proposals from current source evidence."""

import json
from collections.abc import Sequence
from os.path import relpath
from pathlib import Path

from pydantic import TypeAdapter

from book_ocr.contracts.ontology import BookOntology
from book_ocr.contracts.taxonomy import BookTaxonomyMappings
from book_ocr.contracts.term_candidates import BookTermCandidates
from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.candidates.config import CandidateConfig
from book_ocr.knowledge.candidates.extract import collect_candidates
from book_ocr.knowledge.ontology.build import (
    ONTOLOGY_DIRNAME,
    load_source,
    ontology_from_source,
    write_record,
)
from book_ocr.knowledge.ontology.source import BookSource
from book_ocr.knowledge.taxonomy.decisions import read_mapping_decisions
from book_ocr.knowledge.taxonomy.input import Scheme, SchemeInput, load_scheme, read_scheme_input
from book_ocr.knowledge.taxonomy.match import propose_mappings
from book_ocr.knowledge.taxonomy.terms import BookTerms
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP
from book_ocr.recovery.review.lock import review_lock

MAPPINGS_RELATIVE = f"{ONTOLOGY_DIRNAME}/taxonomy-mappings.json"
_INPUTS = f"{ONTOLOGY_DIRNAME}/taxonomy-inputs.json"
_INPUT_ADAPTER = TypeAdapter(list[SchemeInput])
_ACRONYMS = CandidateConfig(enabled_types=["acronym"])


def taxonomy_inputs_path(run_dir: Path) -> Path:
    return run_dir / _INPUTS


def registered_inputs(run_dir: Path) -> list[SchemeInput]:
    path = taxonomy_inputs_path(run_dir)
    if not path.is_file():
        return []
    return _INPUT_ADAPTER.validate_json(path.read_bytes())


def align_taxonomy(
    run_dir: Path, manifests: Sequence[Path] = (), *, output: Path | None = None
) -> BookTaxonomyMappings:
    """Pin the given manifests (or reuse pinned inputs) and publish the run's mapping record."""
    with review_lock(run_dir):
        inputs = [_relative_input(path, run_dir) for path in manifests] or registered_inputs(
            run_dir
        )
        if not inputs:
            raise ValueError("supply at least one taxonomy manifest with --scheme")
        record = _build(run_dir, _schemes(run_dir, inputs))
        if manifests:
            write_record(
                json.dumps(_INPUT_ADAPTER.dump_python(inputs, mode="json"), indent=2) + "\n",
                taxonomy_inputs_path(run_dir),
            )
        write_record(taxonomy_json(record), output or run_dir / MAPPINGS_RELATIVE)
        return record


def current_alignment(run_dir: Path) -> BookTaxonomyMappings | None:
    """Derive review rows from the current recovery instead of trusting a stale publication."""
    schemes = _schemes(run_dir, registered_inputs(run_dir))
    return _build(run_dir, schemes) if schemes else None


def alignment_for_vault(
    run_dir: Path, source: BookSource, book: BookOntology, candidates: BookTermCandidates
) -> BookTaxonomyMappings | None:
    schemes = _schemes(run_dir, registered_inputs(run_dir))
    if not schemes:
        return None
    if "acronym" not in candidates.enabled_types:
        candidates = collect_candidates(source, _ACRONYMS)
    return _align(run_dir, source, book, candidates, schemes)


def taxonomy_json(record: BookTaxonomyMappings) -> str:
    payload = record.model_dump(mode="json", exclude_none=True)
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def _relative_input(manifest: Path, run_dir: Path) -> SchemeInput:
    manifest = manifest.resolve()
    settings = read_scheme_input(manifest)
    return settings.model_copy(update={"file": relpath(settings.path(manifest.parent), run_dir)})


def _schemes(run_dir: Path, inputs: list[SchemeInput]) -> list[Scheme]:
    if len({item.scheme_id for item in inputs}) != len(inputs):
        raise ValueError("taxonomy manifest scheme IDs must be distinct")
    return [load_scheme(spec, run_dir) for spec in sorted(inputs, key=lambda row: row.scheme_id)]


def _build(run_dir: Path, schemes: list[Scheme]) -> BookTaxonomyMappings:
    source = load_source(run_dir, SECTION_CHAR_CAP, None, None)
    claims = apparatus_claims(source)
    book = ontology_from_source(source, claims)
    candidates = collect_candidates(source, _ACRONYMS, claims)
    return _align(run_dir, source, book, candidates, schemes)


def _align(
    run_dir: Path,
    source: BookSource,
    book: BookOntology,
    candidates: BookTermCandidates,
    schemes: list[Scheme],
) -> BookTaxonomyMappings:
    terms = BookTerms(source, candidates)
    decisions = read_mapping_decisions(run_dir)
    proposals = [row for scheme in schemes for row in propose_mappings(book, terms, scheme)]
    return BookTaxonomyMappings(
        source_sha256=book.source_sha256,
        schemes=[item.metadata for item in schemes],
        mappings=[
            row.model_copy(update={"state": decisions[row.mapping_id]})
            if row.mapping_id in decisions
            else row
            for row in proposals
        ],
    )
