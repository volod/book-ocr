"""Corpus projection: content, page citations, stable ids, revisions, and the licence gate.

What a consumer does with the projection -- ingest, chunk page metadata, gold-span refusal over a
marker, and the egress refusal of a local-only document -- is that consumer's contract test.
"""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.keys import document_key
from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.projection import PdfCitations
from book_ocr.contracts.references import BookReferences
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.support.fsutil import sha256_file
from book_ocr.testing.project_sample import CHAPTER_TEXT, admit_page_two, sample_run
from tests.helpers.corpus import document_path

RUNNER = CliRunner()
# The metadata sidecar keys of a first publication; a later one adds `previous_publication`.
_METADATA_FIELDS = {
    "acquisition_run_id",
    "capture_id",
    "capture_time",
    "document_citation",
    "document_key",
    "document_part",
    "extended_name",
    "identity_level",
    "language",
    "text_key",
    "licence",
    "payload_digest",
    "publication",
    "source_system",
    "source_uri",
}


def _docs(root: Path) -> list[Path]:
    return sorted(path for path in root.glob("book-*.md") if path.is_file())


def _text(root: Path) -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in _docs(root))


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_projection_is_content_with_exact_page_spans(tmp_path: Path) -> None:
    run = sample_run(tmp_path)
    out = tmp_path / "corpus"
    result = RUNNER.invoke(
        book_app,
        [
            "project",
            str(run),
            "--out",
            str(out),
            "--licence",
            "redistributable",
            "--language",
            "en",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "TOK-BODY" not in result.output
    assert "ALPHA" not in result.output
    body = _text(out)
    assert "PN-PAGE-ONE" not in body
    assert "RUNNING-HEADER" not in body
    assert "Previous" not in body
    assert "Contents" not in body
    assert "[!" not in body
    assert "$$" in body and r"\tag{1-1}" in body
    assert "| a | b |" in body
    assert "{{book-ocr-marker:unresolved:" in body
    assert CHAPTER_TEXT in body and "TOK-BODY-SEC" in body
    source_sha256 = sha256_file(run / "source" / "book.pdf")
    for path in _docs(out):
        text = path.read_text(encoding="utf-8")
        # The extended name is the only text before the recovered text (test_front_matter.py).
        assert text.startswith("---\ntitle: ")
        _assert_sidecar(path, text, source_sha256)
        _assert_references(path, text)
        _assert_metadata(path, source_sha256)


def _assert_metadata(path: Path, source_sha256: str) -> None:
    meta = json.loads(path.with_name(path.name + ".metadata.json").read_text(encoding="utf-8"))
    # A consumer's governance reader keys on these names. `source_system` must stay a non-local
    # system: a consumer keeps an acquired document's earlier revisions only then.
    assert set(meta) == _METADATA_FIELDS
    assert meta["language"] == "en"
    assert meta["source_system"] == "book-ocr"
    assert meta["licence"] == "redistributable"
    assert meta["payload_digest"] == source_sha256
    assert meta["document_key"] == document_key(path.name)


def _assert_sidecar(path: Path, text: str, source_sha256: str) -> None:
    raw = path.with_suffix(".citations.json").read_text(encoding="utf-8")
    PdfCitations.model_validate_json(raw)
    payload = json.loads(raw)
    assert payload["schema_id"] == "llb.pdf-citations"
    # A consumer pairs the projection with its own conversion of the same scan by this digest.
    assert payload["diagnostics"]["source_sha256"] == source_sha256
    covered = ""
    cursor = 0
    assert payload["doc_id"] == document_key(path.name)
    for page in payload["pages"]:
        assert page["char_start"] == cursor
        covered += text[page["char_start"] : page["char_end"]]
        cursor = page["char_end"]
        for block in page["blocks"]:
            assert text[block["char_start"] : block["char_end"]]
            assert block["vault_file"].startswith("content/") and block["vault_file"].endswith(
                ".md"
            )
            assert block["vault_anchor"]
            assert "region" in block
            assert block["block_id"]
            for marker in block["markers"]:
                # A consumer refuses a gold span by the row's own reason and offsets, never by
                # re-reading the text: every field must agree with the token it locates.
                token = text[marker["char_start"] : marker["char_end"]]
                found = MARKER.fullmatch(token)
                assert found is not None
                assert (marker["reason"], marker["block_id"]) == (found[1], found[2])
                assert (marker["start"], marker["end"]) == (int(found[3]), int(found[4]))
    assert covered == text


def _assert_references(path: Path, text: str) -> None:
    sidecar = path.with_name(path.name + ".references.json")
    record = BookReferences.model_validate_json(sidecar.read_text(encoding="utf-8"))
    assert record.doc_id == document_key(path.name)
    assert record.hierarchy and record.hierarchy[0].level == "book"
    for item in record.citations:
        assert text[item.cue_start : item.cue_end].strip()
        if item.target is not None:
            target = document_path(path.parent, item.target.doc_id).read_text(encoding="utf-8")
            assert target[item.target.char_start : item.target.char_end].strip()


def test_reprojection_is_identical_and_a_correction_revises(tmp_path: Path) -> None:
    run = sample_run(tmp_path)
    out = tmp_path / "corpus"
    first_result = project_corpus(run, out, "redistributable", language="en")
    first = _snapshot(out)
    again = project_corpus(run, out, "redistributable", language="en")
    assert again.revisions == 0
    assert _snapshot(out) == first
    marked = next(
        path for path in _docs(out) if "{{book-ocr-marker:unresolved:" in path.read_text()
    )
    kept = marked.read_bytes()
    admit_page_two(run)
    revised = project_corpus(
        run, out, "redistributable", language="en", history=first_result.history
    )
    assert revised.revisions == 1
    assert marked.read_bytes() == kept
    added = [path for path in _docs(out) if path.relative_to(out).as_posix() not in first]
    assert len(added) == 1
    meta = json.loads(added[0].with_name(added[0].name + ".metadata.json").read_text())
    rows = {row.publication: row for row in revised.history.record.publications}
    assert rows[meta["previous_publication"]].revision == document_key(marked.name)
    assert rows[meta["publication"]].document == rows[meta["previous_publication"]].document
    revised_text = added[0].read_text(encoding="utf-8")
    assert "ALPHA 1 BETA" in revised_text
    assert "p0002-b0001" not in revised_text
    assert "{{book-ocr-marker:page-failed:p0003:" in revised_text


def test_local_only_is_recorded_and_a_missing_licence_refuses(tmp_path: Path) -> None:
    run = sample_run(tmp_path)
    out = tmp_path / "local"
    project_corpus(run, out, "local-only", language="en")
    for path in _docs(out):
        meta = json.loads(path.with_name(path.name + ".metadata.json").read_text())
        assert meta["licence"] == "local-only"
        assert path.with_name(path.name + ".references.json").is_file()
    missing = RUNNER.invoke(book_app, ["project", str(run), "--out", str(tmp_path / "none")])
    assert missing.exit_code == 2
    with pytest.raises(ValueError, match="required"):
        project_corpus(run, tmp_path / "blank", "  ")
    with pytest.raises(ValueError, match="unknown redistribution class"):
        project_corpus(run, tmp_path / "other", "public-domain")


def test_a_changed_class_reaches_every_earlier_revision(tmp_path: Path) -> None:
    """Audit regression: a downgrade must not leave an old revision redistributable."""
    run = sample_run(tmp_path)
    out = tmp_path / "corpus"
    first = project_corpus(run, out, "redistributable", language="en")
    admit_page_two(run)
    second = project_corpus(run, out, "redistributable", language="en", history=first.history)
    assert second.revisions == 1
    before = {path.name: path.read_bytes() for path in _docs(out)}
    project_corpus(run, out, "local-only", language="en", history=second.history)
    classes = {
        path.name: json.loads(path.with_name(path.name + ".metadata.json").read_text())["licence"]
        for path in _docs(out)
    }
    assert len(classes) == len(before) > 1
    assert set(classes.values()) == {"local-only"}
    assert {path.name: path.read_bytes() for path in _docs(out)} == before
