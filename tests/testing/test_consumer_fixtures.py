"""The synthetic consumer fixtures expose the on-disk contracts through public names."""

import json
from pathlib import Path

import pytest
from kn_ontology.contracts.graph import BookKnowledgeGraph, EntityNode
from kn_ontology.contracts.ontology import BookOntology
from kn_ontology.contracts.taxonomy import BookTaxonomyMappings
from rdflib import RDF, SKOS, Graph, Literal
from rdflib.namespace import DCTERMS

from book_ocr.contracts.keys import document_key
from book_ocr.contracts.markers import marker_token
from book_ocr.contracts.package import BookReviewSummary
from book_ocr.contracts.projection import (
    BOOK_OCR_PARSER,
    CITATION_SUFFIX,
    SOURCE_METADATA_SUFFIX,
    PdfCitations,
)
from book_ocr.contracts.references import BookReferences
from book_ocr.contracts.structure import ITEM_KINDS
from book_ocr.knowledge_package import read_package
from book_ocr.recovery.publication.projection.constants import PARSER
from book_ocr.recovery.review.constants import CLEAR_DECISION, ENTER_TEXT
from book_ocr.recovery.review.decide import apply_review_decision
from book_ocr.recovery.review.io import read_queue
from book_ocr.testing.knowledge_package import write_fixture_package
from book_ocr.testing.projected import PageFragment, write_projected_document
from book_ocr.testing.review_run import write_orphaned_queue


def test_projected_document_cites_planted_fragments(tmp_path: Path) -> None:
    token = marker_token("unresolved", "p0003-b0000", 0, 1)
    path = write_projected_document(
        tmp_path,
        [PageFragment(2, "p0002-b0000", "Gauge"), PageFragment(3, "p0003-b0000", token, "\n")],
    )
    row = PdfCitations.model_validate_json(path.with_suffix(CITATION_SUFFIX).read_bytes())
    assert row.parser == BOOK_OCR_PARSER == PARSER == "book-ocr"
    assert [(part.page, part.char_start, part.char_end) for part in row.pages] == [
        (2, 0, 5),
        (3, 5, len(path.read_text())),
    ]
    (marker,) = row.pages[1].blocks[0]["markers"]
    assert path.read_text()[marker["char_start"] : marker["char_end"]] == token
    refs = BookReferences.model_validate_json(path.with_suffix(".md.references.json").read_bytes())
    assert refs.doc_id == row.doc_id == document_key(path.name)
    assert ITEM_KINDS == ("figure", "table", "equation")
    other = write_projected_document(
        tmp_path,
        [PageFragment(2, "p0002-b0000", "Gauge"), PageFragment(3, "p0003-b0000", token, "\n")],
        node_id="book/chapter-2",
    )
    assert other != path and other.read_bytes() == path.read_bytes()


def test_projected_document_binds_the_source_pdf_a_consumer_names(tmp_path: Path) -> None:
    """A consumer pairs a projection with its own conversion of the same PDF by this digest."""
    digest = "0f" * 32
    path = write_projected_document(
        tmp_path,
        [PageFragment(1, "p0001-b0000", "Gauge")],
        source="scans/book.pdf",
        source_sha256=digest,
    )
    row = PdfCitations.model_validate_json(path.with_suffix(CITATION_SUFFIX).read_bytes())
    assert (row.source, row.diagnostics["source_sha256"]) == ("scans/book.pdf", digest)
    meta = json.loads(path.with_name(path.name + SOURCE_METADATA_SUFFIX).read_bytes())
    assert meta["payload_digest"] == digest
    with pytest.raises(ValueError, match="64 lowercase hex"):
        write_projected_document(tmp_path, [], source_sha256="ABC")


def test_orphaned_fixture_can_be_reopened_and_cleared(tmp_path: Path) -> None:
    path = write_orphaned_queue(tmp_path)
    (entry,) = read_queue(path).entries
    (prior,) = entry.priors
    assert prior.reason == "block_changed"
    assert prior.decision == ENTER_TEXT
    assert prior.replacement == "The setting is five."
    assert not entry.verdict
    assert not apply_review_decision(path, 0, CLEAR_DECISION).entries[0].verdict


def test_the_fixture_package_reads_through_public_names_only(tmp_path: Path) -> None:
    """A consumer's import test: verify, then read each member by its published model."""
    archive = write_fixture_package(tmp_path)
    package = read_package(archive)
    manifest = package.manifest
    assert manifest.licence == "local-only" and manifest.language == "en"
    ontology = BookOntology.model_validate_json(package.member("ontology/ontology.json"))
    graph = BookKnowledgeGraph.model_validate_json(package.member("ontology/graph.json"))
    mappings = BookTaxonomyMappings.model_validate_json(package.member("ontology/mappings.json"))
    summary = BookReviewSummary.model_validate_json(package.member("review/summary.json"))
    assert ontology.concepts and graph.edges and mappings.mappings and summary.markers
    for member in manifest.members:
        if member.role == "citations":
            assert PdfCitations.model_validate_json(package.member(member.path)).pages
        # No host path or user name leaves the run: the tree it was built in is never named.
        assert str(tmp_path).encode() not in package.member(member.path)
    assert str(tmp_path).encode() not in package.files["manifest.json"]


def test_the_fixture_skos_scheme_lists_concepts_and_typed_terms(tmp_path: Path) -> None:
    """KN checks the SKOS copy against the records: concepts plus the graph's typed terms."""
    package = read_package(write_fixture_package(tmp_path))
    ontology = BookOntology.model_validate_json(package.member("ontology/ontology.json"))
    graph = BookKnowledgeGraph.model_validate_json(package.member("ontology/graph.json"))
    turtle = Graph().parse(data=package.member("ontology/book.ttl").decode(), format="turtle")
    prefix = "urn:book-ocr:ontology:"
    listed = {
        str(subject).removeprefix(prefix) for subject in turtle.subjects(RDF.type, SKOS.Concept)
    }
    entities = {node.node_id for node in graph.nodes if isinstance(node, EntityNode)}
    assert entities
    assert listed == {concept.concept_id for concept in ontology.concepts} | entities
    (scheme,) = turtle.subjects(RDF.type, SKOS.ConceptScheme)
    assert turtle.value(scheme, DCTERMS.accessRights) == Literal(package.manifest.licence)
