"""The source-grounded ontology of a recovered book: concepts, aliases, and relationships."""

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
