"""Every corpus document opens with its extended name, and nothing after it moves.

The front matter is the only difference from a projection without it: after `text_start`, the
text and every offset in the citations and references sidecars are those of the bare projection,
and the metadata sidecar names the result's citation.
"""

import json
from pathlib import Path

import pytest
import yaml

from book_ocr.contracts.projection import PdfCitations
from book_ocr.contracts.scan_condition import scan_condition_name
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.publication.projection import build as projection_build
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.projection.front import front_matter
from book_ocr.recovery.publication.projection.spans import RenderedDocument
from book_ocr.recovery.publication.vault.constants import SECTION_CAP_FLOOR
from book_ocr.testing.project_sample import sample_run

_OFFSETS = frozenset(
    {
        "char_start",
        "char_end",
        "text_start",
        "text_end",
        "cue_start",
        "cue_end",
        "term_start",
        "term_end",
        "parent_start",
        "parent_end",
    }
)
_Corpus = dict[str, dict[str, object]]


def _bare(document: RenderedDocument, _title: str) -> tuple[RenderedDocument, int]:
    return document, 0


def _corpus(out: Path) -> _Corpus:
    """Each document by its logical key: its id, text, and three sidecars."""
    found: _Corpus = {}
    for path in sorted(out.glob("book-*.md")):
        meta = json.loads(path.with_name(path.name + ".metadata.json").read_text("utf-8"))
        found[meta["book_logical_key"]] = {
            "doc_id": path.name,
            "text": path.read_text("utf-8"),
            "meta": meta,
            "citations": json.loads(path.with_suffix(".citations.json").read_text("utf-8")),
            "references": json.loads(
                path.with_name(path.name + ".references.json").read_text("utf-8")
            ),
        }
    return found


def _unshift(value: object, doc_id: str, starts: dict[str, int], ids: dict[str, str]) -> object:
    """Offsets moved back by the front matter of the document they index, ids renamed."""
    if isinstance(value, list):
        return [_unshift(item, doc_id, starts, ids) for item in value]
    if not isinstance(value, dict):
        return value
    own = str(value.get("doc_id", doc_id))
    row: dict[str, object] = {}
    for key, item in value.items():
        if key == "doc_id":
            row[key] = ids[str(item)]
        elif key in _OFFSETS and isinstance(item, int):
            row[key] = max(0, item - starts[own])
        else:
            row[key] = _unshift(item, own, starts, ids)
    return row


@pytest.mark.parametrize("cap", [12000, SECTION_CAP_FLOOR])
def test_documents_open_with_their_extended_name_and_nothing_else_moves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cap: int
) -> None:
    run = sample_run(tmp_path)
    project_corpus(run, tmp_path / "named", "local-only", language="en", section_cap=cap)
    with monkeypatch.context() as patch:
        patch.setattr(projection_build, "with_front_matter", _bare)
        project_corpus(run, tmp_path / "bare", "local-only", language="en", section_cap=cap)
    named, bare = _corpus(tmp_path / "named"), _corpus(tmp_path / "bare")
    identity = read_identity(run)
    assert identity is not None and set(named) == set(bare)
    starts = {str(doc["doc_id"]): doc["citations"]["diagnostics"]["text_start"]
              for doc in named.values()}  # fmt: skip
    ids = {str(named[key]["doc_id"]): str(bare[key]["doc_id"]) for key in named}
    parts = 0
    for key, doc in named.items():
        text, meta, start = str(doc["text"]), doc["meta"], starts[str(doc["doc_id"])]
        name = meta["extended_name"]
        assert text.startswith(front_matter(name)) and start == len(front_matter(name))
        assert yaml.safe_load(text.split("---", 2)[1]) == {"title": name}
        assert f" In: {identity.citation} " in name and name.endswith(").")
        assert meta["document_citation"] == identity.citation
        assert meta["identity_level"] == identity.level
        assert meta["text_key"] == [token.token for token in identity.text_key.tokens]
        parts += "(part " in name
        # After text_start: the bare text, and every offset of the bare sidecars.
        assert text[start:] == bare[key]["text"]
        PdfCitations.model_validate(doc["citations"])
        first = doc["citations"]["pages"][0]
        assert (first["char_start"], first["text_start"]) == (0, start)
        for sidecar in ("citations", "references"):
            moved = _unshift(doc[sidecar], str(doc["doc_id"]), starts, ids)
            assert moved == bare[key][sidecar], sidecar
        assert meta == bare[key]["meta"]
    # The floor cap splits a node, and each part says so.
    assert (parts > 0) == (cap == SECTION_CAP_FLOOR)


def test_the_scan_condition_names_the_citation(tmp_path: Path) -> None:
    run = sample_run(tmp_path)
    out = tmp_path / "corpus"
    project_corpus(run, out, "local-only", language="en")
    identity = read_identity(run)
    assert identity is not None
    record = json.loads((out / scan_condition_name(identity.source_sha256)).read_text("utf-8"))
    assert record["schema_version"] == "1.1.0"
    assert record["document_citation"] == identity.citation
