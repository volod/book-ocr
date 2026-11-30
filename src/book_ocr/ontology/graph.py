"""Build and publish the accepted graph of one resolved recovery run."""

import json
from pathlib import Path

from book_ocr.contracts.graph import (
    BookKnowledgeGraph,
    ConceptNode,
    GraphEdge,
    NativeScheme,
    ReferenceConcept,
)
from book_ocr.contracts.taxonomy import BookTaxonomyMappings
from book_ocr.ontology.apparatus import apparatus_claims
from book_ocr.ontology.build import ONTOLOGY_DIRNAME, ontology_from_source, write_record
from book_ocr.ontology.candidate_config import load_candidate_config
from book_ocr.ontology.candidates import collect_candidates
from book_ocr.ontology.graph_structure import (
    cross_reference_edges,
    graph_sections,
    hierarchy_edges,
    index_edges,
    structure_nodes,
)
from book_ocr.ontology.graph_terms import entity_edges, entity_nodes, graph_id, mention_edges
from book_ocr.ontology.skos import skos_turtle
from book_ocr.ontology.source import source_projection
from book_ocr.ontology.taxonomy_build import alignment_for_vault
from book_ocr.project.language import detect_language
from book_ocr.render.constants import SECTION_CAP_FLOOR, SECTION_CHAR_CAP
from book_ocr.render.grammar import load_grammar
from book_ocr.render.load import load_book
from book_ocr.render.names import book_slug

GRAPH_FILENAME = "graph.json"
SKOS_FILENAME = "book.ttl"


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
    if section_cap < SECTION_CAP_FLOOR:
        raise ValueError(f"section cap must be at least {SECTION_CAP_FLOOR}")
    if slug is not None and slug != book_slug(slug):
        raise ValueError("slug must be lowercase ASCII words and hyphens")
    native = NativeScheme(language=language) if language is not None else None
    settings = load_candidate_config(candidate_config)
    loaded = load_book(run_dir)
    grammar = load_grammar(reference_grammar)
    projection = source_projection(loaded, section_cap, slug or book_slug(loaded.pdf.name), grammar)
    source = projection.source
    sections = graph_sections(loaded.structure, projection)
    claims = apparatus_claims(source)
    ontology = ontology_from_source(source, claims)
    candidates = collect_candidates(source, settings, claims)
    alignment = alignment_for_vault(run_dir, source, ontology, candidates)

    concepts = [ConceptNode(node_id=row.concept_id, concept=row) for row in ontology.concepts]
    entities = list(entity_nodes(source, candidates))
    targets, mappings = _mapped(alignment)
    edges = [
        GraphEdge(
            kind=row.basis,
            relation=row.kind,
            subject=row.subject,
            object=row.object,
            evidence=row.evidence,
        )
        for row in ontology.relationships
    ]
    for concept in ontology.concepts:
        edges.extend(index_edges(concept))
    edges.extend(hierarchy_edges(loaded.structure, projection, sections))
    edges.extend(cross_reference_edges(projection, grammar, sections))
    edges.extend(mention_edges(source, ontology.concepts, sections.by_doc))
    edges.extend(entity_edges(entities, sections.by_doc))
    edges.extend(mappings)
    return BookKnowledgeGraph(
        source_sha256=source.source_sha256,
        scheme=native
        or NativeScheme(language=detect_language("\n".join(doc.text for doc in source.docs))),
        nodes=sorted(
            [*concepts, *entities, *structure_nodes(loaded.structure, sections), *targets],
            key=lambda node: node.node_id,
        ),
        edges=sorted(edges, key=_edge_order),
    )


def _mapped(
    alignment: BookTaxonomyMappings | None,
) -> tuple[list[ConceptNode], list[GraphEdge]]:
    if alignment is None:
        return [], []
    schemes = {scheme.scheme_id: scheme for scheme in alignment.schemes}
    targets: dict[str, ConceptNode] = {}
    edges: list[GraphEdge] = []
    for row in alignment.mappings:
        if row.state != "accepted":
            continue
        node_id = graph_id("reference", row.scheme_id, row.reference_id)
        targets[node_id] = ConceptNode(
            node_id=node_id,
            concept=ReferenceConcept(
                scheme=schemes[row.scheme_id],
                reference_id=row.reference_id,
                label=row.reference_label,
            ),
        )
        edges.append(
            GraphEdge(
                kind="mapped",
                relation=row.kind,
                subject=row.concept_id,
                object=node_id,
                evidence=row.evidence,
                mapping_id=row.mapping_id,
            )
        )
    return list(targets.values()), edges


def _edge_order(edge: GraphEdge) -> tuple[str, str, str, str, str, int, int, str]:
    first = edge.evidence[0]
    return (
        edge.kind,
        edge.relation,
        edge.subject,
        edge.object,
        first.doc_id,
        first.char_start,
        first.char_end,
        edge.mapping_id or "",
    )


def graph_json(graph: BookKnowledgeGraph) -> str:
    return (
        json.dumps(graph.model_dump(mode="json", exclude_none=True), indent=2, sort_keys=True)
        + "\n"
    )


def write_knowledge_graph(graph: BookKnowledgeGraph, directory: Path) -> tuple[Path, Path]:
    """Publish graph.json and book.ttl under an explicit output directory."""
    turtle = skos_turtle(graph)
    return (
        write_record(graph_json(graph), directory / GRAPH_FILENAME),
        write_record(turtle, directory / SKOS_FILENAME),
    )


def default_graph_directory(run_dir: Path) -> Path:
    return run_dir / ONTOLOGY_DIRNAME
