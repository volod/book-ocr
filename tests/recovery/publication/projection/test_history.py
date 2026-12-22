"""Which revision and publication each part gets: corrected, restored, moved, and refused."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.keys import MAIN_HISTORY, document_key
from book_ocr.contracts.publication import PublicationHistory
from book_ocr.contracts.segmentation import Segmentation, SegmentPart, SegmentRun
from book_ocr.recovery.document.structure.io import read_structure, structure_path, write_structure
from book_ocr.recovery.identity.record import identity_path
from book_ocr.recovery.publication.projection.build import ProjectionResult, project_corpus
from book_ocr.recovery.publication.projection.history import HistoryError, HistoryState, advance
from book_ocr.recovery.publication.projection.identity import identified
from book_ocr.recovery.publication.projection.write import ProjectedDocument
from book_ocr.testing.project_sample import admit_page_two, sample_run
from tests.helpers.corpus import corpus_history, history_path

_RESOLVED = "pages/p0002/resolved.json"
_SOURCE = "a" * 64


def _project(run: Path, out: Path, history: HistoryState | None = None) -> ProjectionResult:
    return project_corpus(run, out, "redistributable", language="en", history=history)


def _bytes(root: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(root.iterdir())}


def _chain(record: PublicationHistory, document: str) -> list[tuple[str, str | None]]:
    return [
        (row.publication, row.previous) for row in record.publications if row.document == document
    ]


def test_the_same_inputs_give_the_same_keys_names_history_and_bytes(tmp_path: Path) -> None:
    run = sample_run(tmp_path)
    first = _project(run, tmp_path / "one")
    second = _project(run, tmp_path / "two")
    assert first.documents == second.documents and first.history == second.history
    assert _bytes(tmp_path / "one") == _bytes(tmp_path / "two")
    unchanged = _project(run, tmp_path / "one", first.history)
    assert unchanged.revisions == 0 and unchanged.history == first.history
    assert _bytes(tmp_path / "one") == _bytes(tmp_path / "two")


def test_a_correction_moves_only_its_part_and_a_restored_text_is_published_again(
    tmp_path: Path,
) -> None:
    run, out = sample_run(tmp_path), tmp_path / "corpus"
    original = (run / _RESOLVED).read_bytes()
    first = _project(run, out)
    admit_page_two(run)
    second = _project(run, out, first.history)
    (run / _RESOLVED).write_bytes(original)
    third = _project(run, out, second.history)

    assert (first.revisions, second.revisions, third.revisions) == (0, 1, 1)
    assert third.documents == first.documents
    moved = [index for index, pair in enumerate(zip(first.documents, second.documents, strict=True))
             if pair[0] != pair[1]]  # fmt: skip
    assert len(moved) == 1 and len(first.documents) > 1
    record = third.history.record
    assert len(record.parts) == len(first.documents) and not record.continuity
    changed = record.current_publications()[moved[0]].document
    chain = _chain(record, changed)
    assert [previous for _, previous in chain] == [None, chain[0][0], chain[1][0]]
    assert len({row.revision for row in record.publications if row.document == changed}) == 2
    for part in record.parts:
        assert len(_chain(record, part.document)) == (3 if part.document == changed else 1)
    assert corpus_history(out) == third.history
    assert _project(run, out, third.history).revisions == 0


def test_a_directory_history_is_never_reset_or_forked(tmp_path: Path) -> None:
    run, out = sample_run(tmp_path), tmp_path / "corpus"
    first = _project(run, out)
    admit_page_two(run)
    before = _bytes(out)
    with pytest.raises(HistoryError, match="does not continue; name it as the previous history"):
        _project(run, out)
    assert _bytes(out) == before
    second = _project(run, out, first.history)
    # Another writer that starts from the first head would claim the same predecessor.
    text = (run / _RESOLVED).read_text(encoding="utf-8").replace("ALPHA 1 BETA", "ALPHA 7 BETA")
    assert text.count("ALPHA 7 BETA") > 1
    (run / _RESOLVED).write_text(text, encoding="utf-8")
    after = _bytes(out)
    with pytest.raises(HistoryError, match="does not continue"):
        _project(run, out, first.history)
    assert _bytes(out) == after
    assert _project(run, out, second.history).revisions == 1


def test_an_independent_history_needs_its_own_id_and_place(tmp_path: Path) -> None:
    run, out = sample_run(tmp_path), tmp_path / "corpus"
    main = _project(run, out)
    draft = project_corpus(
        run, tmp_path / "draft", "local-only", language="en", history_id="example:draft"
    )
    assert draft.documents == main.documents
    assert draft.history.record.history_id == "example:draft"
    assert main.history.record.history_id == MAIN_HISTORY
    assert not set(draft.history.record.current) & set(main.history.record.current)
    with pytest.raises(HistoryError, match="publish 'example:draft' somewhere else"):
        project_corpus(run, out, "local-only", language="en", history_id="example:draft")
    with pytest.raises(HistoryError, match="is 'example:draft', not 'book-ocr:main'"):
        project_corpus(
            run,
            tmp_path / "again",
            "local-only",
            language="en",
            history=draft.history,
            history_id=MAIN_HISTORY,
        )


def test_a_first_part_inserted_before_the_others_takes_no_key_or_history(tmp_path: Path) -> None:
    run, out = sample_run(tmp_path), tmp_path / "corpus"
    first = _project(run, out)
    structure = read_structure(structure_path(run))
    (chapter,) = structure.hierarchy.children
    # The chapter now opens one block later, so its old heading becomes a part of its own.
    later = chapter.model_copy(update={"block_id": "p0001-b0003"})
    root = structure.hierarchy.model_copy(update={"children": [later]})
    write_structure(structure_path(run), structure.model_copy(update={"hierarchy": root}))
    second = _project(run, out, first.history)

    old, new = first.history.record, second.history.record
    assert new.segmentation_sha256 != old.segmentation_sha256
    assert len(second.documents) == len(first.documents) + 1
    before = {part.document for part in old.parts}
    rows = new.current_publications()
    assert not {row.document for row in rows} & before
    assert all(row.previous is None for row in rows) and second.revisions == 0
    assert new.publications[: len(old.publications)] == old.publications
    relations = {row.document: (row.continues, row.relation) for row in new.continuity}
    assert set(relations) == {row.document for row in rows}
    assert {continues for continues, _ in relations.values()} == before
    kinds = [relations[row.document][1] for row in rows]
    assert kinds.count("same-blocks") == 1 and kinds.count("shares-blocks") == 2
    # A reader of the directory finds both generations, each under its own keys.
    assert {document_key(path.name) for path in out.glob("book-*.md")} >= set(first.documents)


def _advance(
    previous: HistoryState | None, *parts: tuple[str, str], source: str = _SOURCE
) -> HistoryState:
    """One published chapter whose parts hold these blocks and texts."""
    segmentation = Segmentation(
        source_sha256=source,
        parts=[
            SegmentPart(node_id="book/chapter-1", part_index=index, runs=[SegmentRun(blocks=[key])])
            for index, (key, _) in enumerate(parts)
        ],
    )
    documents = [
        ProjectedDocument(text, (), "note", "book/chapter-1", index)
        for index, (_, text) in enumerate(parts)
    ]
    return advance(previous, segmentation, identified(documents, segmentation))


def test_an_inserted_part_never_slides_an_index_onto_other_text() -> None:
    first = _advance(None, ("b1", "Alpha\n"), ("b2", "Beta\n"))
    second = _advance(first, ("b0", "New\n"), ("b1", "Alpha\n"), ("b2", "Beta\n"))
    old = {row.document for row in first.record.publications}
    rows = second.record.current_publications()
    assert not {row.document for row in rows} & old
    places = {part.document: part for part in second.record.parts}
    continued = {
        places[row.document].part_index: places[row.continues].part_index
        for row in second.record.continuity
    }
    assert continued == {1: 0, 2: 1}
    # Returning to the first segmentation finds its parts and their unchanged heads again.
    third = _advance(second, ("b1", "Alpha\n"), ("b2", "Beta\n"))
    assert third.record.publications == second.record.publications
    assert third.record.current == first.record.current


def test_identical_texts_have_their_own_parts_and_books() -> None:
    record = _advance(None, ("b1", "Blank form.\n"), ("b2", "Blank form.\n")).record
    one, two = record.current_publications()
    assert one.text_sha256 == two.text_sha256
    assert one.document != two.document and one.revision != two.revision
    other = _advance(None, ("b1", "Blank form.\n"), source="b" * 64).record
    assert other.current_publications()[0].revision not in {one.revision, two.revision}
    with pytest.raises(HistoryError, match="belongs to another source"):
        _advance(_advance(None, ("b1", "A\n"), source="b" * 64), ("b1", "A\n"))


def test_a_changed_citation_revises_the_documents_that_print_it(tmp_path: Path) -> None:
    run, out = sample_run(tmp_path), tmp_path / "corpus"
    first = _project(run, out)
    path = identity_path(run)
    record = json.loads(path.read_bytes())
    path.write_text(json.dumps({**record, "citation": "Another planted title. 2026."}), "utf-8")
    second = _project(run, out, first.history)
    assert second.citation == "Another planted title. 2026."
    assert second.revisions == len(first.documents)
    old, new = first.history.record, second.history.record
    assert new.parts == old.parts and not new.continuity
    heads = zip(old.current_publications(), new.current_publications(), strict=True)
    assert all(row.previous == head.publication for head, row in heads)


def test_a_damaged_history_or_document_is_refused(tmp_path: Path) -> None:
    run, out = sample_run(tmp_path), tmp_path / "corpus"
    first = _project(run, out)
    document = out / f"{first.documents[0]}.md"
    text = document.read_bytes()
    document.write_bytes(text + b"added\n")
    with pytest.raises(ValueError, match="holds other text than the document its key names"):
        _project(run, out, first.history)
    assert document.read_bytes() == text + b"added\n"
    document.write_bytes(text)
    (descriptor,) = out.glob("segmentation-*.json")
    kept = descriptor.read_bytes()
    for damage, message in (
        (None, "which is missing"),
        (kept.replace(b":", b": "), "not in its canonical form"),
        (kept.replace(b"p0001-b0003", b"p0001-b0009"), "does not match its digest"),
    ):
        descriptor.unlink() if damage is None else descriptor.write_bytes(damage)
        with pytest.raises(HistoryError, match=message):
            corpus_history(out)
        with pytest.raises(HistoryError, match=message):
            _project(run, out, first.history)
        descriptor.write_bytes(kept)


def test_a_new_class_reaches_every_document_and_no_key(tmp_path: Path) -> None:
    run, out = sample_run(tmp_path), tmp_path / "corpus"
    first = _project(run, out)
    admit_page_two(run)
    second = _project(run, out, first.history)
    third = project_corpus(run, out, "local-only", language="en", history=second.history)
    assert third.history == second.history
    metas = [json.loads(path.read_bytes()) for path in out.glob("*.metadata.json")]
    assert len(metas) == len(first.documents) + 1
    assert {meta["licence"] for meta in metas} == {"local-only"}


def test_the_command_continues_the_named_history(tmp_path: Path) -> None:
    run, out = sample_run(tmp_path), tmp_path / "corpus"
    _project(run, out)
    admit_page_two(run)
    args = ["project", str(run), "--out", str(out), "--licence", "redistributable"]
    args += ["--language", "en"]
    refused = CliRunner().invoke(book_app, args)
    assert refused.exit_code == 2 and "--history" in " ".join(refused.stderr.split())
    named = CliRunner().invoke(book_app, [*args, "--history", str(history_path(out))])
    assert named.exit_code == 0 and "1 revision(s)" in named.output, named.output
