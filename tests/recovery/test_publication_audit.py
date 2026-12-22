"""Exercise the production commands on a longer book and follow a block to source pixels."""

import json
import re
import shutil
from pathlib import Path

import numpy as np
import pymupdf
import pytest
import typer

from book_ocr.contracts.references import BookReferences
from book_ocr.recovery.document.structure.io import read_structure, structure_path
from book_ocr.recovery.preprocess import images
from book_ocr.recovery.publication.projection import write
from book_ocr.recovery.publication.validate.constants import MARKER_MISMATCH, QUEUE_STALE
from book_ocr.recovery.publication.vault import swap
from book_ocr.recovery.review.constants import ENTER_TEXT
from book_ocr.recovery.review.decide import apply_review_decision
from book_ocr.recovery.review.io import queue_path, read_queue, write_queue
from book_ocr.testing.stages import SimulatedKill
from book_ocr.testing.synthetic_book import write_scan
from book_ocr.testing.synthetic_pages import DISPUTE, FAILED_PAGE
from tests.helpers.corpus import corpus_history, history_path
from tests.helpers.synthetic_publish import _snapshot, _vault_text
from tests.recovery.publication_fixture import (
    _END,
    _LONG,
    _REPEATED_FOLIO_PAGE,
    _book,
    _measured_render,
    _project,
    _render,
    _run,
    _settle,
)

_UNRESOLVED = "{{book-ocr-marker:unresolved:"


def test_publication_and_resume_on_a_long_book(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    short, _ = _run(write_scan(tmp_path / "library/control.pdf"), tmp_path / "short")
    control = _measured_render(short, tmp_path / "control", monkeypatch)
    scan = write_scan(tmp_path / "library/scan.pdf", page_count=_LONG, color_page=_LONG)
    clean, _ = _run(scan, tmp_path / "clean-run")
    resumed, mounted = _run(scan, tmp_path / "resumed-run", kill=True)
    clean_vault = tmp_path / "clean-vault"
    vault = tmp_path / "vault"
    long = _measured_render(clean, clean_vault, monkeypatch)
    assert long.count > 4 * control.count
    assert 0 < control.peak <= 2 and 0 < long.peak <= 2
    _retry_publication(resumed, vault, monkeypatch)
    assert _portable(_snapshot(vault)) == _portable(_snapshot(clean_vault))
    _fallback_pixels(scan, resumed, vault)

    corpus = tmp_path / "corpus"
    clean_corpus = tmp_path / "clean-corpus"
    _retry_projection(resumed, corpus, monkeypatch)
    _project(clean, clean_corpus)
    assert _portable(_snapshot(corpus)) == _portable(_snapshot(clean_corpus))
    _ambiguous(resumed, vault, corpus)
    _source_block(corpus, vault, scan.name)
    marked = next(doc for doc in sorted(corpus.glob("book-*.md")) if _UNRESOLVED in doc.read_text())
    _review_revision(resumed, corpus, marked.stem, mounted)


def _retry_publication(run: Path, vault: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _render(run, vault)
    expected = _snapshot(vault)
    prior = vault / "previous-render-only.txt"
    prior.touch()
    partial = vault.with_name(f".{vault.name}.partial")
    previous = vault.with_name(f".{vault.name}.trash")
    rmtree = shutil.rmtree

    def interrupt(path: Path, *args: object, **kwargs: object) -> None:
        if path in {partial, previous} and (path / prior.name).is_file():
            assert vault.is_dir() and not prior.exists()
            raise SimulatedKill()
        rmtree(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(swap.shutil, "rmtree", interrupt)
        with pytest.raises(SimulatedKill):
            _render(run, vault)
    assert any((path / prior.name).is_file() for path in (partial, previous))
    _render(run, vault)
    assert not partial.exists() and not previous.exists()
    assert _snapshot(vault) == expected


def _portable(tree: dict[str, bytes]) -> dict[str, bytes]:
    """Compare across run directories while retaining every semantic field."""
    for name in tree:
        if name == "metadata/render.json" or name.endswith(".md.metadata.json"):
            payload = json.loads(tree[name])
            for field in ("run_dir", "acquisition_run_id", "capture_time"):
                payload.pop(field, None)
            tree[name] = json.dumps(payload, sort_keys=True).encode()
    return tree


def _retry_projection(run: Path, corpus: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_record = write.write_record

    def interrupt(content: str, path: Path) -> Path:
        if path.name.endswith(".references.json") and any(corpus.glob("*.md")):
            raise SimulatedKill()
        return write_record(content, path)

    with monkeypatch.context() as patch:
        patch.setattr(write, "write_record", interrupt)
        with pytest.raises(SimulatedKill):
            _project(run, corpus)
    (committed,) = corpus.glob("*.md")
    assert committed.with_suffix(".citations.json").is_file()
    assert committed.with_name(f"{committed.name}.references.json").is_file()
    assert committed.with_name(f"{committed.name}.metadata.json").is_file()
    assert "0 revision(s)" in _project(run, corpus)


def _fallback_pixels(scan: Path, run: Path, vault: Path) -> None:
    with pymupdf.open(scan) as document:
        for page in range(1, _LONG + 1):
            pid = f"p{page:04d}"
            (fallback,) = (vault / "source" / "pages").glob(f"pdf{page:04d}*.png")
            assert fallback.read_bytes() == (run / "pages" / pid / "render/page.png").read_bytes()
            if page in (FAILED_PAGE, _REPEATED_FOLIO_PAGE, _LONG):
                color = pymupdf.csRGB if page == _LONG else pymupdf.csGRAY
                direct = document[page - 1].get_pixmap(dpi=72, colorspace=color)
                assert pymupdf.Pixmap(fallback).samples == direct.samples
    assert len(list((vault / "source/pages").glob("*.png"))) == _LONG
    assert (vault / "source" / scan.name).read_bytes() == scan.read_bytes()


def _ambiguous(run: Path, vault: Path, corpus: Path) -> None:
    # PDF 12 prints a stray 18, but the folio series settles 18 on PDF 11 alone: the structure
    # lists the numeral as claimed twice, and the citation still opens the one page carrying it.
    assert read_structure(structure_path(run)).ambiguous_folios == ["18"]
    page = _REPEATED_FOLIO_PAGE - 1
    assert re.search(rf"on page \[18\]\([^)#]+#\^p{page:04d}\)", _vault_text(vault))
    records = (
        BookReferences.model_validate_json(path.read_bytes())
        for path in corpus.glob("*.references.json")
    )
    (citation,) = [cite for record in records for cite in record.citations if cite.key == "page 18"]
    assert (citation.outcome, citation.reason, citation.fitted) == ("resolved", "", False)
    assert citation.target is not None
    assert citation.target.block_id.startswith(f"p{page:04d}-")
    report = json.loads((vault / "metadata/validation.json").read_bytes())
    assert report["ok"] and report["references"]["ambiguous"].get("page", 0) == 0
    queue = read_queue(queue_path(run))
    write_queue(queue_path(run), queue.model_copy(update={"entries": []}))
    try:
        result = _book("validate", vault, code=1)
        assert QUEUE_STALE in result and MARKER_MISMATCH in result
    finally:
        write_queue(queue_path(run), queue)
    _book("validate", vault)


def _source_block(corpus: Path, vault: Path, source_name: str) -> None:
    (doc,) = [path for path in sorted(corpus.glob("book-*.md")) if "Pyrochlore" in path.read_text()]
    assert len(list((vault / "content").glob("*.md"))) > 1
    citations = json.loads(doc.with_suffix(".citations.json").read_bytes())
    assert citations["source"] == source_name
    page = next(item for item in citations["pages"] if item["page"] == _LONG)
    text = doc.read_text()
    (block,) = [
        item for item in page["blocks"] if text[item["char_start"] : item["char_end"]] == _END
    ]
    assert page["char_start"] <= block["char_start"] < page["char_end"]
    assert block["block_id"].startswith(f"p{_LONG:04d}-")
    note = (vault / block["vault_file"]).read_text()
    assert block["vault_anchor"].startswith(f"p{_LONG:04d}-note-")
    assert f"^{block['vault_anchor']}\n" in note
    assert f"../source/pages/pdf{_LONG:04d}_" in note
    x0, y0, x1, y1 = block["region"]
    (scan_image,) = (vault / "source" / "pages").glob(f"pdf{_LONG:04d}_*.png")
    pixels = images.read_pixels(scan_image)
    height, width = pixels.shape[:2]
    assert 0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height
    crop = pixels[int(y0) : int(y1), int(x0) : int(x1)]
    assert np.any(np.all(crop == (175, 94, 8), axis=2))


def _assert_follows(corpus: Path, revised: str, prior_doc: str, meta: dict[str, object]) -> None:
    """The history and the document's metadata agree that ``revised`` follows ``prior_doc``."""
    history = corpus_history(corpus).record
    (head,) = [row for row in history.publications if row.revision == revised]
    (prior,) = [row for row in history.publications if row.publication == head.previous]
    assert prior.revision == prior_doc and prior.previous is None
    assert (meta["publication"], meta["previous_publication"]) == (head.publication, head.previous)


def _review_revision(run: Path, corpus: Path, prior_doc: str, mounted: typer.Typer) -> None:
    before = _snapshot(corpus)
    path = queue_path(run)
    queue = read_queue(path)
    index = next(
        i
        for i, entry in enumerate(queue.entries)
        if entry.pdf_page == DISPUTE and entry.reason == "unresolved"
    )
    apply_review_decision(path, index, f"{ENTER_TEXT}:2")
    _book("book", "run", "--resume", run, app=mounted)
    _settle(run)
    assert "1 revision(s)" in _project(run, corpus)
    after = _snapshot(corpus)
    (added,) = [name for name in after.keys() - before.keys() if name.endswith(".md")]
    revised = added.removesuffix(".md")
    _assert_follows(corpus, revised, prior_doc, json.loads(after[f"{added}.metadata.json"]))
    assert "The delta is 3.2 kilometres." in after[added].decode()
    changed = [name for name, old in before.items() if after[name] != old]
    reference_sidecar, history_record = sorted(changed)
    assert history_record == history_path(corpus).name
    assert reference_sidecar.endswith(".references.json")
    assert after[reference_sidecar] == before[reference_sidecar].replace(
        f'"doc_id": "{prior_doc}"'.encode(), f'"doc_id": "{revised}"'.encode()
    )
    assert "0 revision(s)" in _project(run, corpus)
    assert _snapshot(corpus) == after
