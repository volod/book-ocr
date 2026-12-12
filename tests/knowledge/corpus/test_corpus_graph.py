"""Cross-book corpus acceptance through rendered vaults and recorded decisions."""

import json
from pathlib import Path

import pymupdf
import pytest
import yaml
from kn_ontology.contracts.corpus_graph import (
    CORPUS_GRAPH_SCHEMA_ID,
    CorpusKnowledgeGraph,
)
from kn_ontology.contracts.taxonomy import MappingDecision
from kn_ontology.corpus.links import CORPUS_GRAPH_FILENAME
from kn_ontology.vault.metadata import OntologyProfile
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.catalog import read_current
from book_ocr.contracts.identity import FieldValue, IdentityDeclarations
from book_ocr.knowledge.corpus.build import build_corpus
from book_ocr.knowledge.corpus.publication import read_book_publication
from book_ocr.knowledge.corpus.validate import validate_corpus
from book_ocr.knowledge.taxonomy.build import align_taxonomy
from book_ocr.knowledge.taxonomy.decisions import save_mapping_decision
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.identity.fields.declared import write_declarations
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.lock import review_lock
from book_ocr.testing import ontology_pages as planted
from book_ocr.testing.taxonomy_scheme import ROOT, TABLE, manifest, planted_schemes
from tests.helpers.synthetic_publish import _snapshot

_TITLE = "Orbital Design: An Engineer's \u00c9dition"
_ISBN = "9780306406157"


def _second_run(tmp_path: Path) -> Path:
    library = tmp_path / "library"
    library.mkdir()
    scan = planted.ontology_pdf(library / "second.pdf")
    with pymupdf.open(scan) as pdf:
        pdf.set_metadata({"title": "Second planted book"})
        pdf.saveIncr()
    pages = planted.layout()
    pages[2] = tuple(
        (*row[:-1], "Dry mass: A dry mixture used in a laboratory.")
        if row[-1].startswith("Dry mass:")
        else row
        for row in pages[2]
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(planted, "layout", lambda: pages)
        run = planted.ontology_run(scan, tmp_path / "runs")
    build_review_queue(run)
    build_structure(run)
    return run


def _verdict(run: Path, target: str, verdict: MappingDecision) -> None:
    record = align_taxonomy(run)
    row = next(
        row for row in record.mappings if row.reference_id == target and row.kind == "exactMatch"
    )
    with review_lock(run):
        save_mapping_decision(run, row.mapping_id, verdict)


def _vault(run: Path, folder: Path, slug: str, profile: OntologyProfile, policy: str) -> Path:
    return build_vault(
        run,
        RenderOptions(
            output=folder / slug, slug=slug, ontology_profile=profile, source_policy=policy
        ),
    )


@pytest.fixture(scope="module")
def corpus_inputs(
    planted_run: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[Path, Path, Path]:
    root = tmp_path_factory.mktemp("cross book")
    right = _second_run(root)
    schemes = planted_schemes(root)
    for run in (planted_run, right):
        write_declarations(
            run,
            IdentityDeclarations(
                title=FieldValue(value=_TITLE, normalized=_TITLE, provenance="operator"),
                isbn=FieldValue(value=_ISBN, normalized=_ISBN, provenance="operator"),
            ),
        )
        align_taxonomy(run, schemes)
        for target in (ROOT + "geo", "direct"):
            _verdict(run, target, "accepted")
    _verdict(right, ROOT + "perigee", "rejected")
    return (
        _vault(planted_run, root, "left", OntologyProfile.OPEN_ONTOLOGIES, "symlink"),
        _vault(right, root, "right", OntologyProfile.ONTOMARK, "reference"),
        right,
    )


def test_cli_groups_only_accepted_reference_memberships(
    corpus_inputs: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    left, right, run = corpus_inputs
    output = tmp_path / "corpus"
    runner = CliRunner()
    command = ["corpus-graph", str(right), str(left), "--out", str(output)]
    result = runner.invoke(book_app, command)
    assert result.exit_code == 0, result.output
    result = runner.invoke(book_app, ["validate-corpus", str(output)])
    assert result.exit_code == 0, result.output
    data = json.loads((output / CORPUS_GRAPH_FILENAME).read_bytes())
    assert data["schema_id"] == CORPUS_GRAPH_SCHEMA_ID
    graph = read_current(data)
    assert isinstance(graph, CorpusKnowledgeGraph)
    assert [book.slug for book in graph.books] == ["left", "right"]
    identity = read_identity(run)
    assert identity is not None and _TITLE in identity.citation
    assert len(graph.hubs) == 2
    for hub in graph.hubs:
        assert {row.source_sha256 for row in hub.members} == {
            book.source_sha256 for book in graph.books
        }
        text = (output / f"hubs/{hub.hub_id}.md").read_text(encoding="ascii")
        assert text.startswith("---\n")
        props = yaml.safe_load(text[4:].split("\n---\n", 1)[0])
        assert props["citations"] == [identity.citation, identity.citation]
    _check_reference_members(graph, left, right)
    _check_homonym(graph, left, right)
    nested = output / "books/left/concepts/geostationary-orbit.md"
    assert "[[books/left/ontology/classes/Concept]]" in nested.read_text()
    assert "[[books/left/concepts/circular-orbit]]" in nested.read_text()
    assert "[[books/left/" not in (left / "concepts/geostationary-orbit.md").read_text()
    assert _snapshot(output) == _snapshot(_repeat(tmp_path, left, right))


def _check_reference_members(graph: CorpusKnowledgeGraph, left: Path, right: Path) -> None:
    targets = {hub.reference.reference_id for hub in graph.hubs if hub.reference is not None}
    assert targets == {ROOT + "geo", "direct"}
    inputs = {row.book.source_sha256: row for row in map(read_book_publication, (left, right))}
    memberships = [row for hub in graph.hubs for row in hub.members]
    for row in memberships:
        book = inputs[row.source_sha256]
        assert book.alignment is not None
        mapping = next(
            item for item in book.alignment.mappings if item.mapping_id == row.mapping_id
        )
        assert mapping.state == "accepted" and mapping.evidence == row.evidence
        assert row.concept_id == mapping.concept_id
        assert row.note == book.notes[row.concept_id]


def _check_homonym(graph: CorpusKnowledgeGraph, left: Path, right: Path) -> None:
    left_publication, right_publication = map(read_book_publication, (left, right))
    dry_masses = [
        next(row for row in item.concepts.values() if row.key == "dry mass")
        for item in (left_publication, right_publication)
    ]
    assert dry_masses[0].definition != dry_masses[1].definition
    known = {row.concept_id for hub in graph.hubs for row in hub.members}
    assert all(row.concept_id not in known for row in dry_masses)


def _repeat(tmp_path: Path, left: Path, right: Path) -> Path:
    # The reference source path is relative to the corpus, so use the same destination depth.
    copy = tmp_path / "repeat"
    build_corpus([left, right], copy)
    return copy


def test_rebuild_invalidates_one_hub_and_preserves_the_other(
    corpus_inputs: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    left, right, run = corpus_inputs
    output = tmp_path / "corpus"
    graph = build_corpus([left, right], output)
    hubs = {
        hub.reference.reference_id: output / f"hubs/{hub.hub_id}.md"
        for hub in graph.hubs
        if hub.reference is not None
    }
    unchanged = hubs[ROOT + "geo"]
    before = unchanged.stat()
    old = _snapshot(output)
    schemes = (right.parent / "main.yaml", right.parent / "sensors.yaml")
    revised = tmp_path / "other-edition.csv"
    revised.write_text(TABLE + "other,Other concept,,sensor\n", encoding="ascii")
    align_taxonomy(run, (schemes[0], manifest(revised, "sensors")))
    _verdict(run, "direct", "accepted")
    try:
        changed = _vault(
            run, right.parent / "changed", "right", OntologyProfile.ONTOMARK, "reference"
        )
        result = build_corpus([left, changed], output)
    finally:
        align_taxonomy(run, schemes)
    assert len(result.hubs) == 1
    assert not hubs["direct"].exists()
    assert unchanged.stat().st_mtime_ns == before.st_mtime_ns
    assert unchanged.read_bytes() == old[unchanged.relative_to(output).as_posix()]
    validate_corpus(output)
    snapshot = _snapshot(output)
    build_corpus([changed, left], output)
    assert _snapshot(output) == snapshot


def test_review_membership_and_failed_publication(
    corpus_inputs: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    left, right, run = corpus_inputs
    decision = tmp_path / "decisions.json"
    members = []
    for vault in (left, right):
        publication = read_book_publication(vault)
        concept = next(row for row in publication.concepts.values() if row.key == "circular orbit")
        members.append(
            {"source_sha256": publication.book.source_sha256, "concept_id": concept.concept_id}
        )
    decision.write_text(
        json.dumps(
            [
                {
                    "decision_id": "same-orbit",
                    "label": "Circular orbit",
                    "reviewer": "fixture",
                    "reason": "Same definition.",
                    "members": members,
                }
            ]
        )
    )
    output = tmp_path / "corpus"
    graph = build_corpus([left, right], output, decisions=decision)
    reviewed = next(hub for hub in graph.hubs if hub.decision is not None)
    assert reviewed.hub_id == "review-same-orbit"
    assert all(row.evidence and row.mapping_id is None for row in reviewed.members)
    snapshot = _snapshot(output)
    bad = _vault(run, tmp_path, "right", OntologyProfile.ONTOMARK, "copy")
    toc = bad / "00_Table_of_Contents.md"
    toc.write_text(toc.read_text() + "\n[broken](missing.md)\n")
    with pytest.raises(ValueError, match="missing file"):
        build_corpus([left, bad], output)
    assert _snapshot(output) == snapshot

    hub = output / "hubs/review-same-orbit.md"
    original = hub.read_bytes()
    assert original.startswith(b"---\ncitations:")
    for changed in (
        original.split(b"\n---\n", 1)[1],
        original.replace(b"#^", b"#^missing-", 1),
    ):
        hub.write_bytes(changed)
        with pytest.raises(ValueError, match="artifact differs"):
            validate_corpus(output)


def test_duplicate_inputs_and_unmanaged_destination_are_refused(
    corpus_inputs: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    left, right, _ = corpus_inputs
    with pytest.raises(ValueError, match="distinct source books"):
        build_corpus([left, left], tmp_path / "duplicate")
    unmanaged = tmp_path / "unmanaged"
    unmanaged.mkdir()
    keep = unmanaged / "notes.md"
    keep.write_text("Operator notes.\n")
    with pytest.raises(ValueError, match="not a book corpus"):
        build_corpus([left, right], unmanaged)
    assert keep.read_text() == "Operator notes.\n"


def test_validator_refuses_an_unscoped_profile_link(
    corpus_inputs: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    left, right, _ = corpus_inputs
    output = tmp_path / "corpus"
    build_corpus([left, right], output)
    note = output / "books/left/concepts/geostationary-orbit.md"
    original = note.read_text()
    qualified = "[[books/left/ontology/classes/Concept]]"
    assert qualified in original
    note.write_text(original.replace(qualified, "[[ontology/classes/Concept]]"))
    with pytest.raises(ValueError, match="unscoped wikilink"):
        validate_corpus(output)
