"""The planted ontology book through run, structure, ontology, render, project, and resume."""

import json
from pathlib import Path

import pytest
from kn_ontology.contracts.evidence import EvidenceSpan
from kn_ontology.contracts.ontology import (
    BookOntology,
    Concept,
    concept_identity,
)
from kn_ontology.ontology.terms import concept_key
from kn_ontology.vault.notes import CONCEPTS_HUB, PROPOSALS_NOTE, note_names
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.review import ReviewQueue
from book_ocr.knowledge.ontology.build import build_ontology, default_path, ontology_json
from book_ocr.knowledge.vault.conventions import BOOK_VAULT
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.constants import ENTER_TEXT
from book_ocr.recovery.review.decide import apply_review_decision
from book_ocr.recovery.review.io import queue_path, read_queue
from book_ocr.testing import ontology_pages as planted
from tests.helpers.corpus import document_path
from tests.helpers.synthetic_publish import _snapshot


def _by_key(record: BookOntology) -> dict[str, Concept]:
    return {concept.key: concept for concept in record.concepts}


def _keys(record: BookOntology) -> dict[str, str]:
    return {concept.concept_id: concept.key for concept in record.concepts}


def test_planted_concepts_aliases_and_relationships_match_the_gold(planted_run: Path) -> None:
    record = build_ontology(planted_run)
    concepts = _by_key(record)
    assert set(concepts) == planted.CONCEPTS
    for key, definition in planted.DEFINITIONS.items():
        assert concepts[key].definition == definition
    # An unresolved digit keeps the definition out and the headword in.
    assert concepts["dry mass"].definition is None
    # A term the index prints but the glossary does not define has no definition of its own.
    assert concepts["orbit"].definition is None and [
        source.kind for source in concepts["orbit"].sources
    ] == ["index"]
    aliases = {
        (concept.key, alias.label) for concept in record.concepts for alias in concept.aliases
    }
    assert aliases == planted.ALIASES
    keys = _keys(record)
    relations = {(row.kind, keys[row.subject], keys[row.object]) for row in record.relationships}
    assert relations == {_canonical(row, concepts) for row in planted.RELATIONSHIPS}
    bases = {row.kind: row.basis for row in record.relationships}
    assert bases["index-subentry"] == "structural" and bases["broader"] == "asserted"


def _canonical(row: tuple[str, str, str], concepts: dict[str, Concept]) -> tuple[str, str, str]:
    """A ``related`` pair is stored with the lower concept id first."""
    kind, left, right = row
    if kind == "related" and concepts[right].concept_id < concepts[left].concept_id:
        return kind, right, left
    return row


def test_unsupported_and_ambiguous_claims_stay_in_review(planted_run: Path) -> None:
    record = build_ontology(planted_run)
    found = {(row.kind, row.reason) for row in record.proposals}
    for kind, reason, word in planted.PROPOSALS:
        assert (kind, reason) in found
        assert any(
            row.kind == kind
            and row.reason == reason
            and word in row.label + row.subject_label + row.object_label
            for row in record.proposals
        ), (kind, reason, word)
    keys = {concept.key for concept in record.concepts}
    # The unresolved headword, the see-only entries, and the shared acronym are not concepts.
    assert not keys & {"transfer orbit", "payload", "delta-v", "clarke orbit", "geo", "acs"}
    labels = {alias.label for concept in record.concepts for alias in concept.aliases}
    assert "ACS" not in labels
    # The negation, the hedge, the ambiguous use, and the unknown object assert nothing.
    by_id = _keys(record)
    # A symmetric `related` pair is stored in key order, so it says nothing about direction.
    pairs = {
        (by_id[row.subject], by_id[row.object])
        for row in record.relationships
        if row.kind != "related"
    }
    assert ("geostationary orbit", "low earth orbit") not in pairs
    assert not any("bus" in pair[0] or "hohmann" in pair[0] for pair in pairs)
    assert not any(pair[0] == "sun sensor" and pair[1] == "attitude sensor" for pair in pairs)


def test_every_accepted_span_is_resolved_text_in_the_corpus(
    planted_run: Path, tmp_path: Path
) -> None:
    record = build_ontology(planted_run)
    corpus = tmp_path / "corpus"
    project_corpus(planted_run, corpus, "local-only", language="en")
    for concept in record.concepts:
        found = concept_identity(record.source_sha256, concept.label, concept.sense_sha256)
        assert concept.concept_id == found.text
        _assert_concept(corpus, concept)
    for relation in record.relationships:
        for row in relation.evidence:
            _assert_cited(corpus, row)
    assert all(proposal.evidence for proposal in record.proposals)


def _assert_concept(corpus: Path, concept: Concept) -> None:
    """Every span the concept rests on is cited, and its label and definition are those spans."""
    for row in _accepted_evidence(concept):
        _assert_cited(corpus, row)
    terms = [row for row in concept.evidence if row.role in ("term", "index-entry")]
    key = concept.key.split("#")[0]
    assert any(concept_key(_text(corpus, row)) == key for row in terms), concept.key
    if concept.definition is not None:
        spans = [row for row in concept.evidence if row.role == "definition"]
        assert _joined(corpus, spans) == concept.definition


def _accepted_evidence(concept: Concept) -> list[EvidenceSpan]:
    rows = list(concept.evidence)
    rows.extend(row for alias in concept.aliases for row in alias.evidence)
    rows.extend(locator.evidence for locator in concept.index_locators)
    return rows


def _assert_cited(corpus: Path, row: EvidenceSpan) -> None:
    """The span is unmarked text of a block that cites this page and opens this anchor."""
    text = _text(corpus, row)
    assert text.strip() and MARKER.search(text) is None
    sidecar = json.loads(
        document_path(corpus, row.doc_id).with_suffix(".citations.json").read_text()
    )
    blocks = [
        (page["page"], block)
        for page in sidecar["pages"]
        for block in page["blocks"]
        if block["block_id"] == row.page.block_id
    ]
    assert len(blocks) == 1, row
    page, block = blocks[0]
    assert page == row.page.page
    assert block["char_start"] <= row.char_start and row.char_end <= block["char_end"]
    assert block["vault_file"] == row.note.file and block["vault_anchor"] == row.note.anchor


def _text(corpus: Path, row: EvidenceSpan) -> str:
    return document_path(corpus, row.doc_id).read_text(encoding="utf-8")[
        row.char_start : row.char_end
    ]


def _joined(corpus: Path, rows: list[EvidenceSpan]) -> str:
    text = document_path(corpus, rows[0].doc_id).read_text(encoding="utf-8")
    return text[rows[0].char_start : rows[-1].char_end]


def test_vault_view_links_every_concept_to_its_evidence(planted_run: Path, tmp_path: Path) -> None:
    vault = build_vault(planted_run, RenderOptions(output=tmp_path / "vault"))
    report = validate_book(vault, planted_run)
    assert report.ok, [(item.check, item.file, item.detail) for item in report.findings]
    record = BookOntology.model_validate_json((vault / "ontology" / "ontology.json").read_text())
    assert ontology_json(record) == ontology_json(build_ontology(planted_run))
    names = note_names(record.concepts, BOOK_VAULT)
    hub = (vault / CONCEPTS_HUB).read_text()
    assert f"]({CONCEPTS_HUB})" in (vault / "00_Table_of_Contents.md").read_text()
    for concept in record.concepts:
        note = (vault / "concepts" / f"{names[concept.concept_id]}.md").read_text()
        assert f"concepts/{names[concept.concept_id]}.md" in hub
        assert f'bocr_concept_id: "{concept.concept_id}"' in note
        for row in concept.evidence:
            assert f"(../{row.note.file}#^{row.note.anchor})" in note
            anchor_note = (vault / row.note.file).read_text()
            assert f"^{row.note.anchor}" in anchor_note
    proposals = (vault / PROPOSALS_NOTE).read_text()
    assert "{{book-ocr-marker:" not in proposals and "\\[unresolved\\]" in proposals
    assert sum(line.startswith("- ") for line in proposals.splitlines()) == len(record.proposals)


def test_publication_repeats_byte_for_byte_after_resume(planted_run: Path, tmp_path: Path) -> None:
    first = build_vault(planted_run, RenderOptions(output=tmp_path / "first"))
    record = ontology_json(build_ontology(planted_run))
    pdf = planted_run.parent.parent / "library" / "planted.pdf"
    resume_run(planted_run, pdf, planted.ontology_registry())
    again = build_vault(planted_run, RenderOptions(output=tmp_path / "again"))
    assert _snapshot(again) == _snapshot(first)
    assert ontology_json(build_ontology(planted_run)) == record
    runner = CliRunner()
    out = tmp_path / "cli" / "ontology.json"
    for _ in range(2):
        result = runner.invoke(book_app, ["ontology", str(planted_run), "--out", str(out)])
        assert result.exit_code == 0, result.output
        assert "concept(s)" in result.output and "Geostationary" not in result.output
    assert out.read_text() == record
    assert (first / "ontology" / "ontology.json").read_text() == record
    assert default_path(planted_run).parent.name == "ontology"


def test_a_reviewer_correction_is_rechecked_before_publication(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    root = tmp_path_factory.mktemp("ontology-review")
    library = root / "library"
    library.mkdir()
    pdf = planted.ontology_pdf(library / "planted.pdf")
    run = planted.ontology_run(pdf, root / "runs")
    build_review_queue(run)
    build_structure(run)
    before = build_ontology(run)
    queue = read_queue(queue_path(run))
    # Each open span is the one character the two readings disagree on.
    headword = _entry(queue, "f")
    statement = _entry(queue, "i")
    apply_review_decision(queue_path(run), headword, f"{ENTER_TEXT}:f")
    # A reviewer who keeps the misreading leaves the object a word the book never defines.
    apply_review_decision(queue_path(run), statement, f"{ENTER_TEXT}:1")
    resume_run(run, pdf, planted.ontology_registry())
    build_structure(run)
    after = build_ontology(run)
    concepts = _by_key(after)
    assert concepts["transfer orbit"].definition == "An orbit that joins two other orbits."
    assert not any(
        row.reason == "unresolved-text" and row.kind == "concept" for row in after.proposals
    )
    sun = [row for row in after.proposals if "sun sensor" in row.subject_label]
    assert [row.reason for row in sun] == ["ungrounded-endpoint"]
    unchanged = {concept.key: concept.concept_id for concept in before.concepts}
    assert all(concepts[key].concept_id == cid for key, cid in unchanged.items())


def _entry(queue: ReviewQueue, raw: str) -> int:
    (index,) = [index for index, entry in enumerate(queue.entries) if entry.raw_text == raw]
    return index
