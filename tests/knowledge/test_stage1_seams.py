"""Stage 1 audit seams between recovery and the ontology and graph a consumer reads.

A rendering parameter that moves every document id and offset must not move a concept,
relationship, proposal, or graph node id: KN mints its own ids from these, and a re-render is
not a new claim. Planted book only.
"""

from pathlib import Path

from book_ocr.knowledge.core.contracts.graph import BookKnowledgeGraph
from book_ocr.knowledge.core.contracts.ontology import BookOntology
from book_ocr.knowledge.graph.build import build_knowledge_graph
from book_ocr.knowledge.ontology.build import build_ontology
from book_ocr.recovery.publication.vault.constants import SECTION_CAP_FLOOR

_NARROW = SECTION_CAP_FLOOR


def _ids(record: BookOntology) -> tuple[set[str], set[str], set[str], set[tuple[str, str]]]:
    concepts = {concept.concept_id for concept in record.concepts}
    relationships = {row.relationship_id for row in record.relationships}
    proposals = {row.proposal_id for row in record.proposals}
    aliases = {
        (concept.concept_id, alias.label)
        for concept in record.concepts
        for alias in concept.aliases
    }
    return concepts, relationships, proposals, aliases


def _graph(record: BookKnowledgeGraph) -> tuple[set[str], set[tuple[str, str, str, str]]]:
    nodes = {node.node_id for node in record.nodes if node.kind != "structure"}
    edges = {
        (edge.kind, edge.relation, edge.subject, edge.object)
        for edge in record.edges
        if not edge.subject.startswith("structure") and not edge.object.startswith("structure")
    }
    return nodes, edges


def _doc_ids(record: BookOntology) -> set[str]:
    return {span.doc_id for concept in record.concepts for span in concept.evidence}


def test_a_section_cap_that_moves_every_offset_keeps_every_ontology_id(planted_run: Path) -> None:
    wide = build_ontology(planted_run)
    narrow = build_ontology(planted_run, section_cap=_NARROW)
    assert _doc_ids(wide) != _doc_ids(narrow), "the parameter must move the evidence documents"
    assert _ids(wide) == _ids(narrow)


def test_a_section_cap_keeps_every_concept_node_and_source_edge(planted_run: Path) -> None:
    wide = build_knowledge_graph(planted_run, language="en")
    narrow = build_knowledge_graph(planted_run, language="en", section_cap=_NARROW)
    assert _graph(wide) == _graph(narrow)
    assert _graph(wide)[1], "the planted book has source edges"
