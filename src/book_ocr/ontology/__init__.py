"""The source-grounded ontology of a recovered book: concepts, aliases, and relationships."""

from typing import TYPE_CHECKING

from book_ocr.support.lazy import lazy_exports

if TYPE_CHECKING:
    from book_ocr.ontology.build import build_ontology, ontology_json, write_ontology
    from book_ocr.ontology.candidate_build import (
        build_term_candidates,
        term_candidates_json,
        write_term_candidates,
    )
    from book_ocr.ontology.candidate_config import CandidateConfig
    from book_ocr.ontology.graph import build_knowledge_graph, graph_json, write_knowledge_graph
    from book_ocr.ontology.skos import skos_turtle
    from book_ocr.ontology.taxonomy_build import align_taxonomy, taxonomy_json

__all__ = [
    "CandidateConfig",
    "align_taxonomy",
    "build_knowledge_graph",
    "build_ontology",
    "build_term_candidates",
    "graph_json",
    "ontology_json",
    "skos_turtle",
    "taxonomy_json",
    "term_candidates_json",
    "write_knowledge_graph",
    "write_ontology",
    "write_term_candidates",
]

__getattr__ = lazy_exports(
    __name__,
    {
        "CandidateConfig": "book_ocr.ontology.candidate_config",
        "align_taxonomy": "book_ocr.ontology.taxonomy_build",
        "build_knowledge_graph": "book_ocr.ontology.graph",
        "build_ontology": "book_ocr.ontology.build",
        "build_term_candidates": "book_ocr.ontology.candidate_build",
        "graph_json": "book_ocr.ontology.graph",
        "ontology_json": "book_ocr.ontology.build",
        "skos_turtle": "book_ocr.ontology.skos",
        "taxonomy_json": "book_ocr.ontology.taxonomy_build",
        "term_candidates_json": "book_ocr.ontology.candidate_build",
        "write_knowledge_graph": "book_ocr.ontology.graph",
        "write_ontology": "book_ocr.ontology.build",
        "write_term_candidates": "book_ocr.ontology.candidate_build",
    },
)
