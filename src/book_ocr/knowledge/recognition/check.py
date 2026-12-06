"""Derive advisory recognition flags from current recovery and reference evidence."""

from pathlib import Path

from book_ocr.contracts.recognition_review import RecognitionFlag
from book_ocr.contracts.review_evidence import EvidenceSpan
from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.candidates.config import CandidateConfig
from book_ocr.knowledge.core.candidates.extract import collect_candidates
from book_ocr.knowledge.core.contracts.evidence import EvidenceSpan as LocatedSpan
from book_ocr.knowledge.core.contracts.taxonomy import BookTaxonomyMappings
from book_ocr.knowledge.core.lexicon.consistency import consistency_flags
from book_ocr.knowledge.core.lexicon.evidence import LexiconFlag, RecognitionText
from book_ocr.knowledge.core.lexicon.labels import lexicon_flags
from book_ocr.knowledge.ontology.build import load_source, ontology_from_source
from book_ocr.knowledge.taxonomy.build import alignment_for_vault
from book_ocr.recovery.evaluation.metrics.text.confusion import step_class
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP


def recognition_cross_check(
    run_dir: Path,
) -> tuple[list[RecognitionFlag], BookTaxonomyMappings | None]:
    source = load_source(run_dir, SECTION_CHAR_CAP, None, None)
    claims = apparatus_claims(source)
    book = ontology_from_source(source, claims)
    terms = collect_candidates(source, CandidateConfig(), claims)
    alignment = alignment_for_vault(run_dir, source, book, terms)
    text = RecognitionText(source, _substitution_class, evidence_key=_review_evidence_key)
    flags = {
        flag.entry_id: _review_flag(flag)
        for flag in [*lexicon_flags(text, book, terms, alignment), *consistency_flags(text, terms)]
    }
    return sorted(flags.values(), key=_order), alignment


def _substitution_class(label: str, observed: str, index: int) -> str | None:
    """The OCR confusion class of reading ``observed[index]`` for ``label[index]``."""
    return step_class("sub", index, index, label, observed)


def _review_evidence_key(span: LocatedSpan) -> str:
    """Keep saved recognition verdicts attached to the same flag IDs."""
    return EvidenceSpan.from_located(span).model_dump_json()


def _review_flag(flag: LexiconFlag) -> RecognitionFlag:
    return RecognitionFlag(
        entry_id=flag.entry_id,
        reason=flag.reason,
        observed=flag.observed,
        expected=flag.expected,
        evidence=[EvidenceSpan.from_located(span) for span in flag.evidence],
        target_page=flag.target_page,
        confusion=flag.confusion,
        mapping_id=flag.mapping_id,
    )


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
