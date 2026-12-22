"""A package names its book once and every member agrees with its manifest."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from rdflib import DCTERMS, RDF, SKOS, Graph, Literal, URIRef

from book_ocr.contracts.package import MANIFEST_NAME
from book_ocr.knowledge_package import PackageError, read_package, write_package
from book_ocr.knowledge_package.constants import ANCHORS_MEMBER, IDENTITY_MEMBER, SKOS_MEMBER
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.publication.projection.front import front_matter
from book_ocr.testing.knowledge_package import planted_package_run


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return planted_package_run(tmp_path_factory.mktemp("planted"))


@pytest.fixture(scope="module")
def folder(planted: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("published") / "planted"
    return write_package(planted, out, "local-only", language="en").path


def _copy(folder: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "copy"
    shutil.copytree(folder, copy)
    return copy


def _resign(folder: Path, path: str, data: bytes) -> None:
    """Replace one member and its manifest digest, so only the content checks can refuse it."""
    (folder / path).write_bytes(data)
    manifest = json.loads((folder / MANIFEST_NAME).read_bytes())
    for member in manifest["members"]:
        if member["path"] == path:
            member["sha256"] = hashlib.sha256(data).hexdigest()
            member["size_bytes"] = len(data)
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")


def test_every_member_names_the_manifests_book(planted: Path, folder: Path) -> None:
    package = read_package(folder)
    identity = read_identity(planted)
    assert identity is not None
    assert package.manifest.identity.citation == identity.citation
    rdf = Graph().parse(data=package.member(SKOS_MEMBER), format="turtle")
    (scheme,) = rdf.subjects(RDF.type, SKOS.ConceptScheme)
    assert set(rdf.objects(scheme, DCTERMS.bibliographicCitation)) == {Literal(identity.citation)}
    assert (
        package.member(IDENTITY_MEMBER)
        == (planted / "metadata/document_identity.json").read_bytes()
    )
    assert (
        package.member(ANCHORS_MEMBER) == (planted / "metadata/content_anchors.json").read_bytes()
    )
    documents = [m.path for m in package.manifest.members if m.role == "document"]
    for path in documents:
        meta = json.loads(package.member(path + ".metadata.json"))
        assert meta["document_citation"] == identity.citation
        assert package.member(path).decode("utf-8").startswith(front_matter(meta["extended_name"]))


@pytest.mark.parametrize("defect", ["changed", "missing", "extra", "wrong-subject"])
def test_a_skos_scheme_without_exactly_its_manifests_citation_is_refused(
    folder: Path, tmp_path: Path, defect: str
) -> None:
    copy = _copy(folder, tmp_path)
    rdf = Graph().parse(copy / SKOS_MEMBER, format="turtle")
    (scheme,) = rdf.subjects(RDF.type, SKOS.ConceptScheme)
    predicate = DCTERMS.bibliographicCitation
    (citation,) = rdf.objects(scheme, predicate)
    if defect != "extra":
        rdf.remove((scheme, predicate, citation))
    if defect in {"changed", "extra"}:
        rdf.add((scheme, predicate, Literal("Another book.")))
    if defect == "wrong-subject":
        rdf.add((URIRef("urn:another:book"), predicate, citation))
    _resign(copy, SKOS_MEMBER, rdf.serialize(format="turtle", encoding="utf-8"))
    with pytest.raises(PackageError, match="concept scheme citation differs from the manifest"):
        read_package(copy)


def test_a_member_naming_another_book_is_refused(folder: Path, tmp_path: Path) -> None:
    copy = _copy(folder, tmp_path)
    manifest = json.loads((copy / MANIFEST_NAME).read_bytes())
    document = next(m["path"] for m in manifest["members"] if m["role"] == "document")
    sidecar = f"{document}.metadata.json"
    meta = json.loads((copy / sidecar).read_bytes())
    meta["document_citation"] = "Other, A. (2001). Another Book."
    _resign(copy, sidecar, json.dumps(meta).encode("utf-8"))
    with pytest.raises(PackageError, match="names another citation than the manifest"):
        read_package(copy)


def test_a_document_without_its_extended_name_is_refused(folder: Path, tmp_path: Path) -> None:
    copy = _copy(folder, tmp_path)
    manifest = json.loads((copy / MANIFEST_NAME).read_bytes())
    document = next(m["path"] for m in manifest["members"] if m["role"] == "document")
    text = (copy / document).read_text(encoding="utf-8")
    _resign(copy, document, text.split("---\n\n", 1)[1].encode("utf-8"))
    with pytest.raises(PackageError, match="does not open with its extended name"):
        read_package(copy)


def test_an_identity_record_that_disagrees_with_the_manifest_is_refused(
    folder: Path, tmp_path: Path
) -> None:
    copy = _copy(folder, tmp_path)
    record = json.loads((copy / IDENTITY_MEMBER).read_bytes())
    record["aliases"] = [*record["aliases"], record["citation"]]
    record["citation"] = "Other, A. (2001). Another Book."
    _resign(copy, IDENTITY_MEMBER, json.dumps(record).encode("utf-8"))
    with pytest.raises(PackageError, match="does not match the manifest's identity block"):
        read_package(copy)


def test_anchors_with_a_different_count_are_refused(folder: Path, tmp_path: Path) -> None:
    copy = _copy(folder, tmp_path)
    record = json.loads((copy / ANCHORS_MEMBER).read_bytes())
    added = "00" * 8
    assert added not in record["anchors"]
    record["anchors"] = sorted([*record["anchors"], added])
    _resign(copy, ANCHORS_MEMBER, json.dumps(record).encode("utf-8"))

    with pytest.raises(PackageError, match="does not match the identity text key"):
        read_package(copy)


def test_a_manifest_needs_its_identity_block_and_key_registry(folder: Path, tmp_path: Path) -> None:
    copy = _copy(folder, tmp_path)
    original = json.loads((copy / MANIFEST_NAME).read_bytes())
    for field in ("identity", "key_registry_sha256"):
        manifest = {name: value for name, value in original.items() if name != field}
        (copy / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
        with pytest.raises(PackageError, match=f"invalid manifest: .*\n{field}\n.*required"):
            read_package(copy)
    manifest = {**original, "key_registry_sha256": "0" * 64}
    (copy / MANIFEST_NAME).write_text(json.dumps(manifest) + "\n", encoding="utf-8")
    with pytest.raises(PackageError, match="key registry snapshot"):
        read_package(copy)
