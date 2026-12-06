"""Propose mappings from current source evidence and apply the recorded verdicts."""

from book_ocr.knowledge.core.contracts.ontology import BookOntology
from book_ocr.knowledge.core.contracts.taxonomy import BookTaxonomyMappings, MappingDecision
from book_ocr.knowledge.core.contracts.term_candidates import BookTermCandidates
from book_ocr.knowledge.core.port import EvidenceSource
from book_ocr.knowledge.core.taxonomy.input import Scheme
from book_ocr.knowledge.core.taxonomy.match import propose_mappings
from book_ocr.knowledge.core.taxonomy.terms import BookTerms


def align(
    source: EvidenceSource,
    book: BookOntology,
    candidates: BookTermCandidates,
    schemes: list[Scheme],
    decisions: dict[str, MappingDecision],
) -> BookTaxonomyMappings:
    """Every proposal for ``schemes``; a mapping with a recorded verdict carries it as state."""
    terms = BookTerms(source, candidates)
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
