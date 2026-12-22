"""The knowledge package: every member verified, classed, and openable in its own corpus.

The planted ontology book is recovered, structured, aligned to the planted reference schemes,
and queued once; each test packages it again, which never changes the run.
"""

import hashlib
import json
from collections import Counter
from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path
from typing import get_args

import pytest
from jsonschema.validators import validator_for
from kn_ontology.contracts.evidence import EvidenceSpan
from kn_ontology.contracts.graph import BookKnowledgeGraph
from kn_ontology.contracts.ontology import BookOntology
from kn_ontology.contracts.taxonomy import BookTaxonomyMappings
from kn_ontology.layout import MAPPINGS_RELATIVE
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from book_ocr.contracts.catalog import read_current
from book_ocr.contracts.keys import document_key
from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.package import (
    MANIFEST_NAME,
    BookReviewSummary,
    KnowledgePackageManifest,
    MemberRole,
)
from book_ocr.knowledge import build_knowledge_graph, build_ontology
from book_ocr.knowledge_package import KnowledgePackage, PackageError, read_package, write_package
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.review.io import queue_path, read_queue
from book_ocr.support.metadata import project_info
from book_ocr.testing.knowledge_package import planted_package_run
from tests.paths import PROJECT_ROOT

_CLASS = "local-only"


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return planted_package_run(tmp_path_factory.mktemp("package"))


@pytest.fixture(scope="module")
def package(planted: Path, tmp_path_factory: pytest.TempPathFactory) -> KnowledgePackage:
    out = tmp_path_factory.mktemp("published") / "planted.zip"
    return read_package(write_package(planted, out, _CLASS, language="en").path)


def _json(package: KnowledgePackage, path: str) -> dict[str, object]:
    payload = json.loads(package.member(path))
    assert isinstance(payload, dict)
    return payload


def test_the_manifest_names_the_run_the_contracts_and_every_member(
    planted: Path, package: KnowledgePackage
) -> None:
    manifest = package.manifest
    config = read_config(planted)
    assert manifest.book_ocr_version == project_info().version
    assert manifest.schema_version == "3.0.0"
    identity = read_identity(planted)
    assert identity is not None
    assert manifest.identity.citation == identity.citation
    assert manifest.identity.folder_name == identity.folder_name
    assert manifest.kn_ontology_version == version("kn-ontology")
    assert {c.schema_id for c in manifest.contracts if c.schema_id.startswith("kn-ontology.")} == {
        "kn-ontology.knowledge-graph",
        "kn-ontology.ontology",
        "kn-ontology.taxonomy-mappings",
    }
    assert (manifest.source.sha256, manifest.source.page_count) == (
        config.source.sha256,
        config.source.page_count,
    )
    assert manifest.source.run_page_count == len(config.pages)
    assert (manifest.run_id, manifest.captured_at) == (config.run_id, config.created_at)
    assert (manifest.licence, manifest.language, manifest.settings.slug) == (
        _CLASS,
        "en",
        identity.folder_name,
    )
    assert {member.role for member in manifest.members} == set(get_args(MemberRole))
    # Every JSON member, and the manifest, validates against the committed schema it names.
    checked = [(MANIFEST_NAME, manifest.schema_id)]
    checked += [(m.path, m.schema_id) for m in manifest.members if m.schema_id is not None]
    contracts = {item.schema_id: item for item in manifest.contracts}
    assert set(contracts) == {schema_id for _, schema_id in checked}
    for path, schema_id in checked:
        contract = contracts[schema_id]
        schema_path = (
            PROJECT_ROOT / "schemas" / schema_id / f"{contract.schema_version}.schema.json"
        )
        schema_bytes = schema_path.read_bytes()
        assert contract.sha256 == hashlib.sha256(schema_bytes).hexdigest()
        schema = json.loads(schema_bytes)
        validator_for(schema)(schema).validate(json.loads(package.files[path]))


def test_the_declared_class_is_on_the_manifest_and_every_member(package: KnowledgePackage) -> None:
    roles = Counter(member.role for member in package.manifest.members)
    classed = [
        member
        for member in package.manifest.members
        if member.role
        in ("metadata", "ontology", "graph", "mappings", "review-summary", "scan-condition")
    ]
    assert len(classed) == roles["document"] + 5
    assert all(_json(package, member.path)["licence"] == _CLASS for member in classed)
    turtle = Graph().parse(data=package.member("ontology/book.ttl").decode(), format="turtle")
    (scheme,) = turtle.subjects(RDF.type, SKOS.ConceptScheme)
    assert isinstance(scheme, URIRef)
    assert list(turtle.objects(scheme, DCTERMS.accessRights)) == [Literal(_CLASS)]


def _spans(package: KnowledgePackage) -> Iterator[tuple[str, EvidenceSpan]]:
    ontology = BookOntology.model_validate_json(package.member("ontology/ontology.json"))
    for concept in ontology.concepts:
        yield from (("accepted", span) for span in concept.evidence)
        for alias in concept.aliases:
            yield from (("accepted", span) for span in alias.evidence)
    for relation in ontology.relationships:
        yield from (("accepted", span) for span in relation.evidence)
    for proposal in ontology.proposals:
        yield from (("proposal", span) for span in proposal.evidence)
    mappings = BookTaxonomyMappings.model_validate_json(package.member("ontology/mappings.json"))
    for mapping in mappings.mappings:
        yield from (("mapping", span) for span in mapping.evidence)
    graph = BookKnowledgeGraph.model_validate_json(package.member("ontology/graph.json"))
    for edge in graph.edges:
        yield from (("edge", span) for span in edge.evidence)


def test_every_evidence_span_opens_in_the_package_corpus(package: KnowledgePackage) -> None:
    docs = {
        document_key(Path(member.path).name): package.member(member.path).decode()
        for member in package.manifest.members
        if member.role == "document"
    }
    seen = Counter()
    for kind, span in _spans(package):
        text = docs[span.doc_id]
        assert 0 <= span.char_start < span.char_end <= len(text), (kind, span)
        seen[kind] += 1
        if kind == "accepted":
            tokens = [(m.start(), m.end()) for m in MARKER.finditer(text)]
            assert all(end <= span.char_start or start >= span.char_end for start, end in tokens)
    assert all(seen[kind] for kind in ("accepted", "proposal", "mapping", "edge")), seen


def test_markers_stay_tokens_and_the_summary_counts_them(
    planted: Path, package: KnowledgePackage
) -> None:
    summary = BookReviewSummary.model_validate_json(package.member("review/summary.json"))
    tokens = Counter(
        match[1]
        for member in package.manifest.members
        if member.role == "document"
        for match in MARKER.finditer(package.member(member.path).decode())
    )
    assert tokens and dict(tokens) == summary.markers
    queue = read_queue(queue_path(planted))
    assert summary.queue_entries == len(queue.entries) > 0
    assert summary.open_mappings == len(queue.taxonomy) > 0


def test_the_records_are_the_runs_own_with_the_class_stamped(
    planted: Path, package: KnowledgePackage
) -> None:
    unstamped = {"licence": None}
    ontology = BookOntology.model_validate_json(package.member("ontology/ontology.json"))
    assert ontology.model_copy(update=unstamped) == build_ontology(planted)
    graph = BookKnowledgeGraph.model_validate_json(package.member("ontology/graph.json"))
    assert graph.model_copy(update=unstamped) == build_knowledge_graph(planted, language="en")
    mappings = BookTaxonomyMappings.model_validate_json(package.member("ontology/mappings.json"))
    published = BookTaxonomyMappings.model_validate_json((planted / MAPPINGS_RELATIVE).read_bytes())
    assert mappings.model_copy(update=unstamped) == published


def _mutated(payload: dict[str, object], change: str) -> dict[str, object]:
    copy = json.loads(json.dumps(payload))
    members, contracts = copy["members"], copy["contracts"]
    if change == "member listed twice":
        members.append(members[0])
    elif change == "manifest lists itself":
        members.append({**members[-1], "path": MANIFEST_NAME})
        members.sort(key=lambda member: member["path"])
    elif change == "unknown contract":
        members[0] = {**members[0], "schema_id": "book-ocr.unknown"}
    elif change == "contract listed twice":
        contracts.append(contracts[0])
    elif change == "parent path":
        members[0] = {**members[0], "path": "../escape.md"}
    elif change == "more pages than the source":
        copy["source"]["run_page_count"] = copy["source"]["page_count"] + 1
    return copy


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("member listed twice", "listed once"),
        ("manifest lists itself", "does not list itself"),
        ("unknown contract", "names a contract the manifest does not list"),
        ("contract listed twice", "listed twice"),
        ("parent path", "String should match pattern"),
        ("more pages than the source", "more pages than its source"),
    ],
)
def test_the_manifest_refuses_an_inconsistent_member_list(
    package: KnowledgePackage, change: str, message: str
) -> None:
    payload = json.loads(package.files[MANIFEST_NAME])
    with pytest.raises(ValueError, match=message):
        KnowledgePackageManifest.model_validate(_mutated(payload, change))


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("markers", {"invented": 1}, "unknown reason"),
        ("queue_entries", 999, "queued entries do not add up"),
        ("open_entries", 999, "open entries do not add up"),
        ("markers", {"unresolved": 999}, "marker counts do not add up"),
        ("pages", "reversed", "listed once, in page order"),
    ],
)
def test_the_summary_refuses_counts_that_do_not_add_up(
    package: KnowledgePackage, field: str, value: object, message: str
) -> None:
    payload = _json(package, "review/summary.json")
    pages = payload["pages"]
    assert isinstance(pages, list)
    payload[field] = [*pages, *pages] if value == "reversed" else value
    with pytest.raises(ValueError, match=message):
        BookReviewSummary.model_validate(payload)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("old schema", "is a 1.1.0 package, not 3.0.0"),
        ("wrong digest", "manifest contract identities, versions, or digests"),
        ("missing contract", "a member names a contract the manifest does not list"),
        ("missing member contract", "wrong manifest role or contract"),
    ],
)
def test_reader_checks_current_contract_identity(
    package: KnowledgePackage, tmp_path: Path, change: str, message: str
) -> None:
    files = package.files.copy()
    manifest = json.loads(files[MANIFEST_NAME])
    if change == "old schema":
        manifest["schema_version"] = "1.1.0"
        del manifest["kn_ontology_version"]
    elif change == "wrong digest":
        row = next(
            row for row in manifest["contracts"] if row["schema_id"] == "kn-ontology.ontology"
        )
        row["sha256"] = "0" * 64
    elif change == "missing contract":
        manifest["contracts"] = [
            row for row in manifest["contracts"] if row["schema_id"] != "kn-ontology.ontology"
        ]
    else:
        row = next(row for row in manifest["members"] if row["role"] == "ontology")
        row["schema_id"] = None
    files[MANIFEST_NAME] = json.dumps(manifest).encode("ascii")
    for name, data in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    with pytest.raises(PackageError, match=message):
        read_package(tmp_path)


def test_catalog_dispatches_packaged_ontology_records_to_library_models(
    package: KnowledgePackage,
) -> None:
    models = {
        "ontology": BookOntology,
        "mappings": BookTaxonomyMappings,
        "graph": BookKnowledgeGraph,
    }
    for member in package.manifest.members:
        if member.role in models:
            assert type(read_current(_json(package, member.path))) is models[member.role]
