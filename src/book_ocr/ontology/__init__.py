"""The source-grounded ontology of a recovered book: concepts, aliases, and relationships."""

from book_ocr.ontology.build import build_ontology, ontology_json, write_ontology
from book_ocr.ontology.candidate_build import (
    build_term_candidates,
    term_candidates_json,
    write_term_candidates,
)
from book_ocr.ontology.candidate_config import CandidateConfig
from book_ocr.ontology.taxonomy_build import align_taxonomy, taxonomy_json

__all__ = [
    "CandidateConfig",
    "align_taxonomy",
    "build_ontology",
    "build_term_candidates",
    "ontology_json",
    "taxonomy_json",
    "term_candidates_json",
    "write_ontology",
    "write_term_candidates",
]
