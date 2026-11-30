"""Derive advisory recognition flags from current recovery and reference evidence."""

from pathlib import Path

from book_ocr.contracts.recognition_review import RecognitionFlag
from book_ocr.contracts.taxonomy import BookTaxonomyMappings
from book_ocr.ontology.apparatus import apparatus_claims
from book_ocr.ontology.build import load_source, ontology_from_source
from book_ocr.ontology.candidate_config import CandidateConfig
from book_ocr.ontology.candidates import collect_candidates
from book_ocr.ontology.recognition_consistency import consistency_flags
from book_ocr.ontology.recognition_evidence import RecognitionText
from book_ocr.ontology.recognition_lexicon import lexicon_flags
from book_ocr.ontology.taxonomy_build import alignment_for_vault
from book_ocr.render.constants import SECTION_CHAR_CAP


def recognition_cross_check(
    run_dir: Path,
) -> tuple[list[RecognitionFlag], BookTaxonomyMappings | None]:
    source = load_source(run_dir, SECTION_CHAR_CAP, None, None)
    claims = apparatus_claims(source)
    book = ontology_from_source(source, claims)
    terms = collect_candidates(source, CandidateConfig(), claims)
    alignment = alignment_for_vault(run_dir, source, book, terms)
    text = RecognitionText(source)
    flags = {
        flag.entry_id: flag
        for flag in [*lexicon_flags(text, book, terms, alignment), *consistency_flags(text, terms)]
    }
    return sorted(flags.values(), key=_order), alignment


def _order(flag: RecognitionFlag) -> tuple[int, str, int, str, int, str]:
    span = flag.evidence[0]
    return (
        span.pdf_page,
        span.block_id,
        span.char_start,
        flag.reason,
        flag.target_page or 0,
        flag.entry_id,
    )
