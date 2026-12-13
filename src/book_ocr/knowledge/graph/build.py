"""Build and publish the accepted graph of one resolved recovery run."""

import json
from dataclasses import dataclass
from pathlib import Path

from kn_ontology.candidates.extract import collect_candidates
from kn_ontology.contracts.graph import BookKnowledgeGraph, EntityNode, NativeScheme
from kn_ontology.contracts.ontology import BookOntology
from kn_ontology.contracts.taxonomy import BookTaxonomyMappings
from kn_ontology.graph.native import edge_order, term_graph
from kn_ontology.graph.skos import skos_turtle
from kn_ontology.graph.terms import entity_edges, mention_edges
from kn_ontology.layout import ONTOLOGY_DIRNAME

from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.candidates.config import load_candidate_config
from book_ocr.knowledge.graph.structure import (
    cross_reference_edges,
    graph_sections,
    hierarchy_edges,
    index_edges,
    structure_nodes,
)
from book_ocr.knowledge.ontology.build import ontology_from_source
from book_ocr.knowledge.ontology.source import source_projection
from book_ocr.knowledge.taxonomy.build import alignment_for_vault
from book_ocr.recovery.publication.citations.grammar import load_grammar
from book_ocr.recovery.publication.published import published_book
from book_ocr.recovery.publication.vault.constants import SECTION_CAP_FLOOR, SECTION_CHAR_CAP
from book_ocr.recovery.publication.vault.names import book_slug
from book_ocr.recovery.publication.vault.notes.citation import default_slug, loaded_citation
from book_ocr.support.fsutil import write_record

GRAPH_FILENAME = "graph.json"
SKOS_FILENAME = "book.ttl"


@dataclass(frozen=True, slots=True)
class KnowledgeRecords:
    """The ontology, the mappings, and the graph of one run, from one projection.

    Every evidence span in the three names a document and offsets of that same projection, so a
    consumer that holds the corpus projected with the same options can open each one.
    """

    ontology: BookOntology
    alignment: BookTaxonomyMappings | None
    graph: BookKnowledgeGraph
    citation: str | None


def build_knowledge_graph(
    run_dir: Path,
    *,
    language: str | None = None,
    section_cap: int = SECTION_CHAR_CAP,
    slug: str | None = None,
    reference_grammar: Path | None = None,
    candidate_config: Path | None = None,
) -> BookKnowledgeGraph:
    """Rebuild from resolved text and currently applicable reviewer mapping decisions."""
    return knowledge_records(
        run_dir,
        language=language,
        section_cap=section_cap,
        slug=slug,
        reference_grammar=reference_grammar,
        candidate_config=candidate_config,
    ).graph


def knowledge_records(
    run_dir: Path,
    *,
    language: str | None = None,
    section_cap: int = SECTION_CHAR_CAP,
    slug: str | None = None,
    reference_grammar: Path | None = None,
    candidate_config: Path | None = None,
) -> KnowledgeRecords:
    """The ontology, its reference mappings, and the graph, built over one projection."""
    if section_cap < SECTION_CAP_FLOOR:
        raise ValueError(f"section cap must be at least {SECTION_CAP_FLOOR}")
    if slug is not None and slug != book_slug(slug):
        raise ValueError("slug must be lowercase ASCII words and hyphens")
    native = NativeScheme(language=language) if language is not None else None
    settings = load_candidate_config(candidate_config)
    loaded = published_book(run_dir)
    grammar = load_grammar(reference_grammar)
    projection = source_projection(loaded, section_cap, slug or default_slug(loaded), grammar)
    source = projection.source
    sections = graph_sections(loaded.structure, projection)
    claims = apparatus_claims(source)
    ontology = ontology_from_source(source, claims)
    candidates = collect_candidates(source, settings, claims)
    alignment = alignment_for_vault(run_dir, source, ontology, candidates)

    terms = term_graph(source, ontology, candidates, alignment, native)
    entities = [node for node in terms.nodes if isinstance(node, EntityNode)]
    edges = list(terms.edges)
    for concept in ontology.concepts:
        edges.extend(index_edges(concept))
    edges.extend(hierarchy_edges(loaded.structure, projection, sections))
    edges.extend(cross_reference_edges(projection, grammar, sections))
    edges.extend(mention_edges(source, ontology.concepts, sections.by_doc))
    edges.extend(entity_edges(entities, sections.by_doc))
    graph = BookKnowledgeGraph(
        source_sha256=source.source_sha256,
        scheme=terms.scheme,
        nodes=sorted(
            [*terms.nodes, *structure_nodes(loaded.structure, sections)],
            key=lambda node: node.node_id,
        ),
        edges=sorted(edges, key=edge_order),
    )
    return KnowledgeRecords(ontology, alignment, graph, loaded_citation(loaded) or None)


def graph_json(graph: BookKnowledgeGraph) -> str:
    return (
        json.dumps(graph.model_dump(mode="json", exclude_none=True), indent=2, sort_keys=True)
        + "\n"
    )


def write_knowledge_graph(
    graph: BookKnowledgeGraph, directory: Path, *, citation: str | None = None
) -> tuple[Path, Path]:
    """Publish graph.json and book.ttl, with the optional citation on the SKOS scheme."""
    turtle = skos_turtle(graph, citation=citation)
    return (
        write_record(graph_json(graph), directory / GRAPH_FILENAME),
        write_record(turtle, directory / SKOS_FILENAME),
    )


def default_graph_directory(run_dir: Path) -> Path:
    return run_dir / ONTOLOGY_DIRNAME
