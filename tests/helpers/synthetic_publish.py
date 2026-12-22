"""Vault, corpus, export-contract, and reviewer checks. The test names the seam that failed."""

import json
from collections.abc import Callable
from pathlib import Path

from kn_ontology.contracts.term_candidates import BookTermCandidates
from kn_ontology.layout import CANDIDATES_RELATIVE

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.projection import (
    CITATION_SUFFIX,
    REFERENCE_SIDECAR_SUFFIX,
    SOURCE_METADATA_SUFFIX,
    PdfCitations,
)
from book_ocr.contracts.references import BookReferences, PrintedCitation
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.document.structure.io import read_structure, structure_path
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.projection.history import HistoryState
from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.publication.vault.constants import CONTENT_DIRNAME, TOC_FILENAME
from book_ocr.recovery.publication.vault.names import anchor_map, book_slug
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.constants import ENTER_TEXT
from book_ocr.recovery.review.decide import apply_review_decision
from book_ocr.recovery.review.io import queue_path
from book_ocr.testing.synthetic_pages import DISPUTE, DISPUTE_TEXT, FIGURE_CAPTION, TABLE_CAPTION
from tests.helpers.corpus import document_path

_State = dict[str, object]
_Step = Callable[[_State], None]


def publish_steps() -> tuple[tuple[str, _Step], ...]:
    return (
        ("render", _render),
        ("validate", _validate),
        ("project", _project),
        ("references", _references),
        ("export-contracts", _contracts),
        ("review", _review),
    )


def _render(state: _State) -> None:
    resumed = _publish(_run(state))
    clean = _publish(_clean(state))
    assert _vault_bytes(resumed) == _vault_bytes(clean)
    text = _vault_text(resumed)
    assert "E = mc^2" in text and "\\tag{2-1}" in text
    table_head, table_tail = TABLE_CAPTION.split("2-1", 1)
    figure_head, figure_tail = FIGURE_CAPTION.split("2-1", 1)
    assert table_head in text and table_tail in text and "| Tank | 1200 |" in text
    assert figure_head in text and figure_tail in text and "![[" in text
    assert "[!unreadable]" in text
    assert "[!page-failed]" in text
    assert "{{book-ocr-marker:" not in text
    state["vault"] = resumed
    state["vault-bytes"] = _vault_bytes(resumed)


def _validate(state: _State) -> None:
    report = validate_book(_vault(state), _run(state))
    assert report.ok, [(item.check, item.file, item.detail) for item in report.findings]


def _project(state: _State) -> None:
    out = _run(state).parent / "corpus"
    result = project_corpus(_run(state), out, "redistributable", language="en", slug="scan")
    assert result.documents
    text = _corpus_text(out)
    assert "{{book-ocr-marker:unresolved:" in text
    assert "{{book-ocr-marker:page-failed:" in text
    marked = next(
        path for path in _docs(out) if "{{book-ocr-marker:unresolved:" in path.read_text()
    )
    state["marked"] = marked.stem
    state["history"] = result.history
    state["corpus"] = out
    state["corpus-bytes"] = _snapshot(out)


def _references(state: _State) -> None:
    corpus = _corpus(state)
    vault = _vault_text(_vault(state))
    anchors = anchor_map(read_structure(structure_path(_run(state))))
    resolved = 0
    for path in corpus.glob("*.references.json"):
        record = BookReferences.model_validate_json(path.read_text(encoding="utf-8"))
        doc = document_path(corpus, record.doc_id).read_text(encoding="utf-8")
        resolved += _citations(corpus, doc, vault, anchors, record)
        _index(doc, record)
    assert resolved >= 2
    assert "Figure 9-9" in _corpus_text(corpus)


def _citations(
    corpus: Path, doc: str, vault: str, anchors: dict[str, str], record: BookReferences
) -> int:
    resolved = 0
    for item in record.citations:
        assert doc[item.cue_start : item.cue_end].strip()
        if item.outcome == "unresolved":
            assert item.reason in {"ambiguous", "gap", "absent"} and item.target is None
            continue
        resolved += _resolved_citation(corpus, vault, anchors, item)
    return resolved


def _resolved_citation(
    corpus: Path, vault: str, anchors: dict[str, str], item: PrintedCitation
) -> int:
    assert item.target is not None
    text = document_path(corpus, item.target.doc_id).read_text(encoding="utf-8")
    assert text[item.target.char_start : item.target.char_end].strip()
    if item.kind == "index":
        return 1
    anchor = anchors.get(item.target.block_id)
    assert anchor and f"#^{anchor}" in vault
    return 1


def _index(doc: str, record: BookReferences) -> None:
    for entry in record.index:
        if doc[entry.term_start : entry.term_end] != "transfer":
            continue
        assert any(page.printed == "11" and page.pdf_page == DISPUTE for page in entry.pages)


def _contracts(state: _State) -> None:
    """What a consumer reads -- the sidecars and the marker token -- parses by contract alone."""
    corpus = _corpus(state)
    for doc in _docs(corpus):
        text = doc.read_text(encoding="utf-8")
        citations = PdfCitations.model_validate_json(
            doc.with_suffix(CITATION_SUFFIX).read_text(encoding="utf-8")
        )
        assert citations.doc_id == doc.stem and citations.pages
        assert all(page.page >= 1 for page in citations.pages)
        assert citations.pages[-1].char_end == len(text)
        BookReferences.model_validate_json(
            doc.with_name(doc.name + REFERENCE_SIDECAR_SUFFIX).read_text(encoding="utf-8")
        )
        meta = json.loads(doc.with_name(doc.name + SOURCE_METADATA_SUFFIX).read_text())
        assert meta["licence"] == "redistributable" and meta["language"] == "en"
        for marker in citations.pages[0].blocks[0].get("markers", []):
            assert MARKER.fullmatch(text[marker["char_start"] : marker["char_end"]])


def _review(state: _State) -> None:
    run = _run(state)
    index = int(state["entry"])
    apply_review_decision(queue_path(run), index, f"{ENTER_TEXT}:2")
    resume_run(run, registry=_registry(state))
    vault = build_vault(run, RenderOptions(slug=book_slug("scan.pdf")))
    validate_book(vault, run)
    after = _vault_bytes(vault)
    before = dict(state["vault-bytes"])
    changed = [name for name in before if before[name] != after.get(name)]
    content = [name for name in changed if name.startswith("content/")]
    assert len(content) == 1
    changed.remove(CANDIDATES_RELATIVE)
    assert all(
        name.startswith(f"review/p{DISPUTE:04d}-") for name in changed if name not in content
    )
    assert "[!page-failed]" in _vault_text(vault)
    assert DISPUTE_TEXT in _vault_text(vault)
    corpus = _corpus(state)
    prior = dict(state["corpus-bytes"])
    revised = project_corpus(
        run,
        corpus,
        "redistributable",
        language="en",
        slug="scan",
        history=_history(state),
    )
    assert revised.revisions == 1
    added = [path for path in _docs(corpus) if path.relative_to(corpus).as_posix() not in prior]
    assert len(added) == 1
    meta = json.loads(
        added[0].with_name(added[0].name + ".metadata.json").read_text(encoding="utf-8")
    )
    rows = {row.publication: row for row in revised.history.record.publications}
    assert rows[meta["previous_publication"]].revision == state["marked"]
    _check_candidate_revision(before, after, str(state["marked"]), added[0].stem)
    assert DISPUTE_TEXT in added[0].read_text(encoding="utf-8")
    assert "{{book-ocr-marker:page-failed:" in _corpus_text(corpus)
    assert document_path(corpus, str(state["marked"])).is_file()


def _check_candidate_revision(
    before: dict[str, bytes], after: dict[str, bytes], old_doc: str, new_doc: str
) -> None:
    """A corrected document rekeys the candidate evidence that opens it."""
    old = BookTermCandidates.model_validate_json(before[CANDIDATES_RELATIVE])
    new = BookTermCandidates.model_validate_json(after[CANDIDATES_RELATIVE])
    revised = [item for item in old.candidates if item.evidence.doc_id == old_doc]
    (heading,) = revised
    assert heading.evidence.method == "heading"
    evidence = heading.evidence.model_copy(update={"doc_id": new_doc})
    expected = [
        item.model_copy(update={"evidence": evidence}) if item == heading else item
        for item in old.candidates
    ]
    assert new == old.model_copy(update={"candidates": expected})


def _publish(run: Path) -> Path:
    build_review_queue(run)
    build_structure(run)
    return build_vault(run, RenderOptions(slug=book_slug("scan.pdf")))


def _vault_bytes(vault: Path) -> dict[str, bytes]:
    # render.json records the absolute run directory, so that one field is set aside.
    skip = {"metadata/processing_report.md", "metadata/validation.json"}
    found = {}
    for path in sorted(vault.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(vault).as_posix()
        if rel in skip:
            continue
        data = path.read_bytes()
        if rel == "metadata/render.json":
            payload = json.loads(data)
            payload.pop("run_dir", None)
            data = json.dumps(payload, indent=2, sort_keys=True).encode("ascii") + b"\n"
        found[rel] = data
    return found


def _vault_text(vault: Path) -> str:
    notes = [vault / TOC_FILENAME, *sorted((vault / CONTENT_DIRNAME).glob("*.md"))]
    return "\n".join(path.read_text(encoding="utf-8") for path in notes if path.is_file())


def _corpus_text(root: Path) -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in _docs(root))


def _docs(root: Path) -> list[Path]:
    return sorted(path for path in root.glob("book-*.md") if path.is_file())


def _snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _run(state: _State) -> Path:
    return state["run"]  # type: ignore[return-value]


def _clean(state: _State) -> Path:
    return state["clean"]  # type: ignore[return-value]


def _registry(state: _State) -> object:
    return state["registry"]


def _vault(state: _State) -> Path:
    return state["vault"]  # type: ignore[return-value]


def _history(state: _State) -> HistoryState:
    return state["history"]  # type: ignore[return-value]


def _corpus(state: _State) -> Path:
    return state["corpus"]  # type: ignore[return-value]
