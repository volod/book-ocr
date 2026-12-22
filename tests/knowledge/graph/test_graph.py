"""Gold graph, source and vault provenance, and deterministic SKOS across resume."""

import json
from collections import Counter
from pathlib import Path

import pytest
from kn_ontology.contracts.graph import (
    BookKnowledgeGraph,
    ConceptNode,
    EntityNode,
    ReferenceConcept,
)
from kn_ontology.contracts.ontology import Concept
from pydantic import ValidationError
from rdflib import DCTERMS, RDF, SKOS, Graph, Literal, URIRef
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.catalog import read_current
from book_ocr.knowledge import (
    align_taxonomy,
    build_knowledge_graph,
    skos_turtle,
    write_knowledge_graph,
)
from book_ocr.knowledge.taxonomy.decisions import save_mapping_decision
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.document.structure.io import read_structure, structure_path, write_structure
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.projection import project_corpus
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.review.lock import review_lock
from book_ocr.testing import ontology_pages as planted
from book_ocr.testing.taxonomy_scheme import ROOT, planted_schemes
from tests.helpers.corpus import document_path

_LANGUAGE = "en-GB"
_VOCAB = "urn:book-ocr:ontology:"


def _read(directory: Path) -> BookKnowledgeGraph:
    graph = read_current(json.loads((directory / "graph.json").read_bytes()))
    assert isinstance(graph, BookKnowledgeGraph)
    return graph


def _concepts(record: BookKnowledgeGraph) -> dict[str, Concept]:
    return {
        node.node_id: node.concept
        for node in record.nodes
        if isinstance(node, ConceptNode) and isinstance(node.concept, Concept)
    }


def _iri(key: str) -> URIRef:
    return URIRef(f"{_VOCAB}{key}")


def test_synthetic_graph_matches_planted_gold(planted_run: Path) -> None:
    record = build_knowledge_graph(planted_run)
    concepts = _concepts(record)
    assert record.scheme.language == "en"
    assert record.scheme.scheme_id == "native"
    assert record.scheme.verification == "unverified"
    assert {item.key for item in concepts.values()} == planted.CONCEPTS
    assert {(item.key, alias.label) for item in concepts.values() for alias in item.aliases} == (
        planted.ALIASES
    )
    relations = {
        _relation(edge.relation, concepts[edge.subject].key, concepts[edge.object].key)
        for edge in record.edges
        if edge.kind == "asserted" or edge.relation == "index-subentry"
    }
    assert relations == {_relation(*row) for row in planted.RELATIONSHIPS}
    assert {node.pdf_page for node in record.nodes if node.kind == "page"} == set(range(1, 7))
    assert {
        (node.label, node.term_type, node.definition)
        for node in record.nodes
        if isinstance(node, EntityNode)
    } == {
        ("DPI", "acronym", "Detector Pulse Integrator"),
        ("SVR", "acronym", "Sun Vector Receiver"),
        ("PTA", "acronym", "Pulse Timing Array"),
        ("q", "symbol", "Dynamic pressure, nominally 12 Pa."),
        ("\u03bb", "symbol", "Wavelength."),
        ("kg", "unit", "kilogram"),
        ("m", "symbol", "Total mass."),
        ("n_p", "symbol", "Number of pulses."),
    }
    kinds = Counter(edge.kind for edge in record.edges)
    assert set(kinds) == {"asserted", "structural", "mention"}
    _check_navigation(record, concepts)


def _relation(kind: str, subject: str, obj: str) -> tuple[str, str, str]:
    if kind == "related" and subject > obj:
        subject, obj = obj, subject
    return kind, subject, obj


def _check_navigation(record: BookKnowledgeGraph, concepts: dict[str, Concept]) -> None:
    parent_edges = [edge for edge in record.edges if edge.relation == "parent"]
    assert parent_edges and all(edge.object.startswith("structure:") for edge in parent_edges)
    cites = [edge for edge in record.edges if edge.relation == "cross-reference"]
    assert len(cites) == 1 and cites[0].object == "page:3"
    assert cites[0].evidence[0].page_number == 1
    locators = {
        (concepts[edge.subject].key, edge.object)
        for edge in record.edges
        if edge.relation == "index-locator"
    }
    assert ("apogee", "page:2") in locators
    mentioned = {
        concepts[edge.object].key
        for edge in record.edges
        if edge.kind == "mention" and edge.object in concepts
    }
    assert {"geostationary orbit", "low earth orbit", "propellant tank"} <= mentioned
    assert not mentioned & {"bus#1", "bus#2"}


def test_export_after_resume_preserves_review_and_vault_evidence(
    planted_run: Path, tmp_path: Path
) -> None:
    mappings = align_taxonomy(planted_run, planted_schemes(tmp_path))
    reviewed = {
        row.reference_id: row.mapping_id for row in mappings.mappings if row.kind == "exactMatch"
    }
    accepted = {reviewed[ROOT + "geo"], reviewed["direct"]}
    with review_lock(planted_run):
        for mapping_id in accepted:
            save_mapping_decision(planted_run, mapping_id, "accepted")
        save_mapping_decision(planted_run, reviewed[ROOT + "perigee"], "rejected")

    args = ["knowledge-graph", str(planted_run), "--language", _LANGUAGE]
    result = CliRunner().invoke(book_app, args)
    assert result.exit_code == 0, result.output
    assert "edge(s)" in result.output and "Geostationary" not in result.output
    directory = planted_run / "ontology"
    record = _read(directory)
    assert {edge.mapping_id for edge in record.edges if edge.kind == "mapped"} == accepted
    assert {
        node.concept.reference_id
        for node in record.nodes
        if isinstance(node, ConceptNode) and isinstance(node.concept, ReferenceConcept)
    } == {ROOT + "geo", "direct"}
    identity = read_identity(planted_run)
    assert identity is not None
    _check_turtle(record, directory / "book.ttl", identity.citation)

    vault = build_vault(planted_run, RenderOptions(output=tmp_path / "vault"))
    corpus = tmp_path / "corpus"
    project_corpus(planted_run, corpus, "local-only", language=_LANGUAGE)
    _check_evidence(record, corpus, vault)

    pdf = planted_run.parent.parent / "library" / "planted.pdf"
    resume_run(planted_run, pdf, planted.ontology_registry())
    after = build_knowledge_graph(planted_run, language=_LANGUAGE)
    alternate = tmp_path / "export"
    graph_path, turtle_path = write_knowledge_graph(after, alternate)
    assert after == record
    assert graph_path.read_bytes() == (directory / graph_path.name).read_bytes()
    assert turtle_path.read_bytes() == skos_turtle(record).encode("ascii")
    result = CliRunner().invoke(book_app, [*args, "--out", str(alternate)])
    assert result.exit_code == 0, result.output
    assert _read(alternate) == record
    assert turtle_path.read_bytes() == (directory / turtle_path.name).read_bytes()


def _check_evidence(record: BookKnowledgeGraph, corpus: Path, vault: Path) -> None:
    for edge in record.edges:
        for evidence in edge.evidence:
            citation_path = document_path(corpus, evidence.doc_id).with_suffix(".citations.json")
            citations = json.loads(citation_path.read_bytes())
            (block,) = [
                block
                for page in citations["pages"]
                if page["page"] == evidence.page_number
                for block in page["blocks"]
                if block["block_id"] == evidence.page.block_id
            ]
            assert block["char_start"] <= evidence.char_start < evidence.char_end
            assert evidence.char_end <= block["char_end"]
            assert block["vault_anchor"] == evidence.note.anchor
            assert block["vault_file"] == evidence.note.file
            assert f"^{evidence.note.anchor}" in (vault / evidence.note.file).read_text()
            text = document_path(corpus, evidence.doc_id).read_text()
            assert text[evidence.char_start : evidence.char_end].strip()
            assert "{{book-ocr-marker:" not in text[evidence.char_start : evidence.char_end]


def _check_turtle(record: BookKnowledgeGraph, path: Path, citation: str) -> None:
    payload = path.read_bytes()
    assert payload.isascii() and skos_turtle(record, citation=citation).encode("ascii") == payload
    triples = Graph().parse(data=payload, format="turtle")
    scheme = URIRef(f"{_VOCAB}{record.source_sha256}:native")
    assert (scheme, RDF.type, SKOS.ConceptScheme) in triples
    assert set(triples.objects(scheme, DCTERMS.bibliographicCitation)) == {Literal(citation)}
    assert (scheme, URIRef(_VOCAB + "verificationState"), Literal("unverified")) in triples

    by_key = {concept.key: _iri(cid) for cid, concept in _concepts(record).items()}
    geo, circle = by_key["geostationary orbit"], by_key["circular orbit"]
    assert (geo, SKOS.broader, circle) in triples
    assert (circle, SKOS.narrower, geo) in triples
    assert (by_key["sun sensor"], SKOS.broader, by_key["sensor"]) in triples
    assert (geo, SKOS.altLabel, Literal("GEO", lang=_LANGUAGE)) in triples
    assert (
        geo,
        SKOS.definition,
        Literal(planted.DEFINITIONS["geostationary orbit"], lang=_LANGUAGE),
    ) in triples
    assert set(triples.subject_objects(SKOS.exactMatch)) == {
        (geo, URIRef(ROOT + "geo")),
        (by_key["sun sensor"], URIRef(_VOCAB + "reference:sensors:direct")),
    }
    assert all(
        not list(triples.triples((None, kind, None)))
        for kind in (SKOS.relatedMatch, SKOS.broadMatch, SKOS.narrowMatch, SKOS.closeMatch)
    )
    notation = Literal("\u03bb")
    (symbol,) = triples.subjects(SKOS.notation, notation)
    assert (symbol, SKOS.prefLabel, Literal("\u03bb", lang=_LANGUAGE)) in triples
    assert (symbol, SKOS.inScheme, scheme) in triples


def test_graph_cli_refuses_missing_run_and_invalid_language(tmp_path: Path) -> None:
    runner = CliRunner()
    out = tmp_path / "out"
    args = ["knowledge-graph", str(tmp_path / "missing"), "--out", str(out)]
    assert runner.invoke(book_app, args).exit_code == 2
    assert runner.invoke(book_app, [*args, "--language", "en@bad"]).exit_code == 2
    assert not out.exists()


def test_duplicate_structure_ids_keep_mentions_on_the_right_pages(tmp_path: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    run = planted.ontology_run(planted.ontology_pdf(library / "repeat.pdf"), tmp_path / "runs")
    build_structure(run)
    path = structure_path(run)
    structure = read_structure(path)
    children = [
        node.model_copy(update={"node_id": "book/repeated"}) if node.pdf_start in {1, 6} else node
        for node in structure.hierarchy.children
    ]
    hierarchy = structure.hierarchy.model_copy(update={"children": children})
    write_structure(path, structure.model_copy(update={"hierarchy": hierarchy}))

    graph = build_knowledge_graph(run)
    repeated = {
        node.node_id: node.pdf_start
        for node in graph.nodes
        if node.kind == "structure" and node.structure_id == "book/repeated"
    }
    entities = {node.node_id: node.label for node in graph.nodes if isinstance(node, EntityNode)}
    assert set(repeated.values()) == {1, 6}
    assert {
        (repeated[edge.subject], entities[edge.object])
        for edge in graph.edges
        if edge.kind == "mention" and edge.subject in repeated and edge.object in entities
    } == {(1, "PTA"), (6, "q"), (6, "\u03bb"), (6, "kg"), (6, "m"), (6, "n_p")}


def test_contract_refuses_edges_with_wrong_kind_or_endpoint(planted_run: Path) -> None:
    payload = build_knowledge_graph(planted_run).model_dump(mode="json")
    edge = next(item for item in payload["edges"] if item["relation"] == "broader")
    original = edge["kind"]
    edge["kind"] = "mention"
    with pytest.raises(ValidationError, match="edge relation does not match"):
        read_current(payload)
    edge["kind"] = original
    edge["object"] = "page:1"
    with pytest.raises(ValidationError, match="edge endpoints"):
        read_current(payload)
