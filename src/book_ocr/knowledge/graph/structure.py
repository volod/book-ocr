"""Source-backed navigation edges from the same projection the vault cites."""

from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

from kn_ontology.contracts.evidence import EvidenceSpan, PageLocator
from kn_ontology.contracts.graph import GraphEdge, PageNode, StructureNode
from kn_ontology.contracts.ontology import Concept
from kn_ontology.contracts.structure import ReferenceTarget as DocumentSpan
from kn_ontology.ontology.documents import SourceDoc

from book_ocr.contracts.references import PrintedCitation
from book_ocr.contracts.structure import DocumentStructure
from book_ocr.knowledge.ontology.source import SourceProjection
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar
from book_ocr.recovery.publication.projection.references import printed_citations
from book_ocr.recovery.publication.vault.names import node_label, walk


@dataclass(frozen=True, slots=True)
class Sections:
    by_node: dict[int, str]
    by_doc: dict[str, str]


def graph_sections(structure: DocumentStructure, projection: SourceProjection) -> Sections:
    """Keep repeated printed numbers distinct, using the actual node attached to each note."""
    nodes = walk(structure.hierarchy)
    counts = Counter(node.node_id for node in nodes)
    seen: Counter[str] = Counter()
    by_node = {}
    for node in nodes:
        key = node.node_id
        seen[key] += 1
        suffix = f":{seen[key]}" if counts[key] > 1 else ""
        by_node[id(node)] = f"structure:{key}{suffix}"
    by_doc = {
        row.doc_id: by_node[id(projection.nodes_by_stem[row.item.stem])]
        for row in projection.documents
    }
    return Sections(by_node, by_doc)


def page_id(page: int) -> str:
    return f"page:{page}"


def structure_nodes(
    structure: DocumentStructure, sections: Sections
) -> Iterator[StructureNode | PageNode]:
    for node in walk(structure.hierarchy):
        yield StructureNode(
            node_id=sections.by_node[id(node)],
            structure_id=node.node_id,
            level=node.level,
            label=node_label(node),
            pdf_start=node.pdf_start,
            pdf_end=node.pdf_end,
        )
    for page in structure.pages:
        yield PageNode(
            node_id=page_id(page.pdf_page),
            pdf_page=page.pdf_page,
            printed=page.printed if page.status == "observed" else None,
        )


def hierarchy_edges(
    structure: DocumentStructure, projection: SourceProjection, sections: Sections
) -> Iterator[GraphEdge]:
    nodes = walk(structure.hierarchy)
    headings = _heading_spans(projection.source.docs, {node.block_id for node in nodes})
    for parent in nodes:
        for child in parent.children:
            evidence = headings.get(child.block_id or "")
            if evidence and not child.fallback:
                yield GraphEdge(
                    kind="structural",
                    relation="parent",
                    subject=sections.by_node[id(child)],
                    object=sections.by_node[id(parent)],
                    evidence=evidence,
                )


def _heading_spans(
    docs: tuple[SourceDoc, ...], heading_ids: set[str | None]
) -> dict[str, list[EvidenceSpan]]:
    headings: dict[str, list[EvidenceSpan]] = defaultdict(list)
    for doc in docs:
        for fragment in doc.fragments:
            if fragment.page is not None and fragment.page.block_id in heading_ids:
                headings[fragment.page.block_id].extend(
                    doc.resolved(fragment.char_start, fragment.char_end, "term", "heading")
                )
    return headings


def cross_reference_edges(
    projection: SourceProjection, grammar: ReferenceGrammar, sections: Sections
) -> Iterator[GraphEdge]:
    docs = {doc.doc_id: doc for doc in projection.source.docs}
    blocks = {
        (doc.doc_id, fragment.page.block_id): fragment.page
        for doc in docs.values()
        for fragment in doc.fragments
        if fragment.page is not None
    }
    for row in projection.documents:
        item, doc_id = row.item, row.doc_id
        # Index locators use accepted index readings.
        if docs[doc_id].role == "index":
            continue
        hits = printed_citations(item, projection.catalog, grammar, projection.locations, False)
        yield from _cite_edges(docs[doc_id], hits, blocks, sections.by_doc)


def _cite_edges(
    doc: SourceDoc,
    hits: list[PrintedCitation],
    blocks: dict[tuple[str, str], PageLocator],
    sections: dict[str, str],
) -> Iterator[GraphEdge]:
    for hit in hits:
        target = hit.target
        if target is None:
            continue
        target_block = blocks.get((target.doc_id, target.block_id))
        if target_block is None:
            continue
        evidence = doc.resolved(hit.cue_start, hit.cue_end, "cross-reference", hit.kind)
        if evidence:
            yield GraphEdge(
                kind="structural",
                relation="cross-reference",
                subject=sections[doc.doc_id],
                object=(
                    page_id(target_block.page) if hit.kind == "page" else sections[target.doc_id]
                ),
                evidence=evidence,
                reference_target=DocumentSpan.model_validate(target.model_dump()),
            )


def index_edges(concept: Concept) -> Iterator[GraphEdge]:
    for locator in concept.index_locators:
        if locator.pdf_page is not None:
            yield GraphEdge(
                kind="structural",
                relation="index-locator",
                subject=concept.concept_id,
                object=page_id(locator.pdf_page),
                evidence=[locator.evidence],
            )
