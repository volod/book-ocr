"""Stage 3 seams: the knowledge package against the Stage 1 artifacts it bundles.

Each test pins a seam the package and consumer tests do not see: the vault the evidence anchors
point into, a re-projection after a review decision, and a rebuild of the run's own ontology
exports. KN's `not_modified` rule keys on the package's files, so the package must move exactly
when its content does.
"""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.package import MANIFEST_NAME
from book_ocr.contracts.projection import LOCAL_ONLY
from book_ocr.knowledge.core.contracts.evidence import EvidenceSpan
from book_ocr.knowledge.core.contracts.graph import BookKnowledgeGraph, ConceptNode, EntityNode
from book_ocr.knowledge.core.contracts.ontology import (
    BookOntology,
    Concept,
)
from book_ocr.knowledge.core.contracts.taxonomy import BookTaxonomyMappings
from book_ocr.knowledge.core.layout import MAPPINGS_RELATIVE
from book_ocr.knowledge.ontology.build import build_ontology, write_ontology
from book_ocr.knowledge_package import KnowledgePackage, PackageError, read_package, write_package
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.publication.vault.constants import SECTION_CAP_FLOOR
from book_ocr.recovery.review.constants import ENTER_TEXT
from book_ocr.recovery.review.decide import apply_review_decision
from book_ocr.recovery.review.io import queue_path, read_queue
from book_ocr.testing.knowledge_package import FIXTURE_LANGUAGE, planted_package_run
from book_ocr.testing.ontology_pages import ontology_registry

ONTOLOGY_EXPORT = "ontology/ontology.json"
SUMMARY = "review/summary.json"
DECIDED_BLOCK = "p0001-b0007"
DECIDED_TEXT = "i"


@pytest.fixture
def planted(tmp_path: Path) -> Path:
    return planted_package_run(tmp_path / "book")


def _package(run: Path, out: Path, **options: object) -> KnowledgePackage:
    written = write_package(run, out, LOCAL_ONLY, language=FIXTURE_LANGUAGE, **options)  # type: ignore[arg-type]
    return read_package(written.path)


def _evidence(package: KnowledgePackage) -> Iterator[EvidenceSpan]:
    ontology = BookOntology.model_validate_json(package.member("ontology/ontology.json"))
    for concept in ontology.concepts:
        yield from concept.evidence
        for alias in concept.aliases:
            yield from alias.evidence
    for relation in ontology.relationships:
        yield from relation.evidence
    for proposal in ontology.proposals:
        yield from proposal.evidence
    mappings = BookTaxonomyMappings.model_validate_json(package.member("ontology/mappings.json"))
    for mapping in mappings.mappings:
        yield from mapping.evidence
    graph = BookKnowledgeGraph.model_validate_json(package.member("ontology/graph.json"))
    for edge in graph.edges:
        yield from edge.evidence
    for node in graph.nodes:
        if isinstance(node, EntityNode):
            yield from node.evidence
        elif isinstance(node, ConceptNode) and isinstance(node.concept, Concept):
            yield from node.concept.evidence


def test_every_package_anchor_opens_in_the_release_vault(planted: Path, tmp_path: Path) -> None:
    """The citation rows and every evidence span name a vault note and block that exist."""
    vault = build_vault(planted, RenderOptions(output=tmp_path / "vault"))
    package = _package(planted, tmp_path / "planted.zip")
    anchors: set[tuple[str, str]] = set()
    for member in package.manifest.members:
        if member.role == "citations":
            for page in json.loads(package.member(member.path))["pages"]:
                anchors |= {(b["vault_file"], b["vault_anchor"]) for b in page["blocks"]}
    spans = list(_evidence(package))
    anchors |= {(span.note.file, span.note.anchor) for span in spans}
    assert spans and anchors
    for vault_file, anchor in sorted(anchors):
        note = vault / vault_file
        assert note.is_file(), vault_file
        assert f"^{anchor}" in note.read_text(encoding="utf-8"), (vault_file, anchor)


def _members(package: KnowledgePackage) -> dict[str, str]:
    return {member.path: member.sha256 for member in package.manifest.members}


def _changed(before: KnowledgePackage, after: KnowledgePackage) -> set[str]:
    old = _members(before)
    return {path for path, sha in _members(after).items() if old.get(path) != sha}


def _corpus(package: KnowledgePackage) -> str:
    return "".join(
        package.member(member.path).decode()
        for member in package.manifest.members
        if member.role == "document"
    )


def test_a_resolved_review_decision_publishes_a_new_package_without_the_marker(
    planted: Path, tmp_path: Path
) -> None:
    """A decision reaches the corpus at the next resolve; each step must move the package.

    Between the decision and the resume the corpus keeps the marker and only the summary's open
    count changes, so a consumer can tell a pending decision from an applied one.
    """
    before = _package(planted, tmp_path / "before.zip")
    queue = read_queue(queue_path(planted))
    index = next(i for i, entry in enumerate(queue.entries) if entry.block_id == DECIDED_BLOCK)
    apply_review_decision(queue_path(planted), index, f"{ENTER_TEXT}:{DECIDED_TEXT}")
    pending = _package(planted, tmp_path / "pending.zip")
    assert _changed(before, pending) == {SUMMARY}
    assert len(MARKER.findall(_corpus(pending))) == len(MARKER.findall(_corpus(before)))
    resume_run(planted, registry=ontology_registry())
    after = _package(planted, tmp_path / "after.zip")
    assert after.package_sha256 not in {before.package_sha256, pending.package_sha256}
    assert any(path.endswith(".md") for path in _changed(pending, after))
    tokens = MARKER.findall(_corpus(after))
    assert DECIDED_BLOCK not in {block for _, block, _, _ in tokens}
    summary = json.loads(after.member(SUMMARY))
    assert (
        sum(summary["markers"].values()) == len(tokens) == len(MARKER.findall(_corpus(before))) - 1
    )


def test_rebuilding_the_runs_ontology_exports_leaves_the_package_unchanged(
    planted: Path, tmp_path: Path
) -> None:
    """The package builds its records from one projection, never from the run's own exports."""
    first = _package(planted, tmp_path / "first.zip")
    smaller = build_ontology(planted, section_cap=SECTION_CAP_FLOOR)
    write_ontology(smaller, planted / ONTOLOGY_EXPORT)
    (planted / MAPPINGS_RELATIVE).write_text("{}", encoding="utf-8")
    again = _package(planted, tmp_path / "again.zip")
    assert again.package_sha256 == first.package_sha256
    other = _package(planted, tmp_path / "other.zip", section_cap=SECTION_CAP_FLOOR)
    assert other.package_sha256 != first.package_sha256
    assert other.manifest.settings.section_cap == SECTION_CAP_FLOOR


@pytest.mark.parametrize(
    ("dropped", "message"),
    [
        (".md.metadata.json", "lacks its sidecar"),
        (".citations.json", "lacks its sidecar"),
        (".md.references.json", "lacks its sidecar"),
        (".md", "has no document"),
        ("ontology/ontology.json", "missing member ontology/ontology.json"),
        ("review/summary.json", "missing member review/summary.json"),
    ],
)
def test_a_package_that_drops_a_member_from_its_own_manifest_is_refused(
    planted: Path, tmp_path: Path, dropped: str, message: str
) -> None:
    """A self-consistent manifest is not enough: the metadata sidecar is a document's class."""
    folder = write_package(
        planted, tmp_path / "dropped", LOCAL_ONLY, language=FIXTURE_LANGUAGE
    ).path
    manifest = json.loads((folder / MANIFEST_NAME).read_bytes())
    victim = next(m for m in manifest["members"] if m["path"].endswith(dropped))
    manifest["members"].remove(victim)
    (folder / victim["path"]).unlink()
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(PackageError, match=message):
        read_package(folder)
