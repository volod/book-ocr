"""Knowledge: the source-grounded ontology, term candidates, taxonomy alignment, and graphs.

The domain reads a recovery through its published projection and builds what a reader navigates.
The source-agnostic part, kn-ontology's staging copy, is `core`: it reads its evidence through a
[port](core/port.py) and imports nothing of recovery. The book adapters beside it implement that
port over the projection (`ontology.source`), the vault (`vault.conventions`), and the run's review
store (`taxonomy.decisions`), read the printed `apparatus`, and publish the records of one run.
`recognition` feeds advisory cross-checks back into recovery review.

The names below are the domain's public entry points, imported on first use. Recovery imports the
domain only through them.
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
    from book_ocr.knowledge.core.corpus.links import local_wikis
    from book_ocr.knowledge.core.graph.skos import skos_turtle
    from book_ocr.knowledge.core.vault.metadata import OntologyProfile
    from book_ocr.knowledge.core.vault.notes import CONCEPTS_HUB
    from book_ocr.knowledge.graph.build import (
        build_knowledge_graph,
        graph_json,
        write_knowledge_graph,
    )
    from book_ocr.knowledge.ontology.build import build_ontology, ontology_json, write_ontology
    from book_ocr.knowledge.recognition.check import recognition_cross_check
    from book_ocr.knowledge.taxonomy.build import (
        align_taxonomy,
        current_alignment,
        registered_inputs,
        taxonomy_inputs_path,
        taxonomy_json,
    )
    from book_ocr.knowledge.taxonomy.decisions import mapping_decisions_path, save_mapping_decision
    from book_ocr.knowledge.vault.findings import ontology_findings
    from book_ocr.knowledge.vault.publication import vault_ontology

__all__ = [
    "CONCEPTS_HUB",
    "CandidateConfig",
    "OntologyProfile",
    "align_taxonomy",
    "build_knowledge_graph",
    "build_ontology",
    "build_term_candidates",
    "current_alignment",
    "graph_json",
    "local_wikis",
    "mapping_decisions_path",
    "ontology_findings",
    "ontology_json",
    "recognition_cross_check",
    "registered_inputs",
    "save_mapping_decision",
    "skos_turtle",
    "taxonomy_inputs_path",
    "taxonomy_json",
    "term_candidates_json",
    "vault_ontology",
    "write_knowledge_graph",
    "write_ontology",
    "write_term_candidates",
]

__getattr__ = lazy_exports(
    __name__,
    {
        "CONCEPTS_HUB": "book_ocr.knowledge.core.vault.notes",
        "CandidateConfig": "book_ocr.knowledge.candidates.config",
        "OntologyProfile": "book_ocr.knowledge.core.vault.metadata",
        "align_taxonomy": "book_ocr.knowledge.taxonomy.build",
        "build_knowledge_graph": "book_ocr.knowledge.graph.build",
        "build_ontology": "book_ocr.knowledge.ontology.build",
        "build_term_candidates": "book_ocr.knowledge.candidates.build",
        "current_alignment": "book_ocr.knowledge.taxonomy.build",
        "graph_json": "book_ocr.knowledge.graph.build",
        "local_wikis": "book_ocr.knowledge.core.corpus.links",
        "mapping_decisions_path": "book_ocr.knowledge.taxonomy.decisions",
        "ontology_findings": "book_ocr.knowledge.vault.findings",
        "ontology_json": "book_ocr.knowledge.ontology.build",
        "recognition_cross_check": "book_ocr.knowledge.recognition.check",
        "registered_inputs": "book_ocr.knowledge.taxonomy.build",
        "save_mapping_decision": "book_ocr.knowledge.taxonomy.decisions",
        "skos_turtle": "book_ocr.knowledge.core.graph.skos",
        "taxonomy_inputs_path": "book_ocr.knowledge.taxonomy.build",
        "taxonomy_json": "book_ocr.knowledge.taxonomy.build",
        "term_candidates_json": "book_ocr.knowledge.candidates.build",
        "vault_ontology": "book_ocr.knowledge.vault.publication",
        "write_knowledge_graph": "book_ocr.knowledge.graph.build",
        "write_ontology": "book_ocr.knowledge.ontology.build",
        "write_term_candidates": "book_ocr.knowledge.candidates.build",
    },
)
