"""Knowledge: the source-grounded ontology, term candidates, taxonomy alignment, and graphs.

The domain reads a recovery through its published projection and builds what a reader navigates:
the accepted ontology (`ontology`, read from the printed `apparatus` and running text), review
`candidates`, `taxonomy` mappings, the per-book `graph` and its SKOS form, the cross-book `corpus`,
and their Obsidian `vault` view. `recognition` feeds advisory cross-checks back into recovery
review. The names below are the domain's public entry points, imported on first use.
"""

from typing import TYPE_CHECKING

from book_ocr.support.lazy import lazy_exports

if TYPE_CHECKING:
    from book_ocr.knowledge.candidates.build import (
        build_term_candidates,
        term_candidates_json,
        write_term_candidates,
    )
    from book_ocr.knowledge.candidates.config import CandidateConfig
    from book_ocr.knowledge.graph.build import (
        build_knowledge_graph,
        graph_json,
        write_knowledge_graph,
    )
    from book_ocr.knowledge.graph.skos import skos_turtle
    from book_ocr.knowledge.ontology.build import build_ontology, ontology_json, write_ontology
    from book_ocr.knowledge.taxonomy.build import align_taxonomy, taxonomy_json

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
        "CandidateConfig": "book_ocr.knowledge.candidates.config",
        "align_taxonomy": "book_ocr.knowledge.taxonomy.build",
        "build_knowledge_graph": "book_ocr.knowledge.graph.build",
        "build_ontology": "book_ocr.knowledge.ontology.build",
        "build_term_candidates": "book_ocr.knowledge.candidates.build",
        "graph_json": "book_ocr.knowledge.graph.build",
        "ontology_json": "book_ocr.knowledge.ontology.build",
        "skos_turtle": "book_ocr.knowledge.graph.skos",
        "taxonomy_json": "book_ocr.knowledge.taxonomy.build",
        "term_candidates_json": "book_ocr.knowledge.candidates.build",
        "write_knowledge_graph": "book_ocr.knowledge.graph.build",
        "write_ontology": "book_ocr.knowledge.ontology.build",
        "write_term_candidates": "book_ocr.knowledge.candidates.build",
    },
)
