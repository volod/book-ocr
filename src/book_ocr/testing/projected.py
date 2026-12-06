"""Minimal projected documents for consumer ingestion tests."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from book_ocr.contracts.projection import LOCAL_ONLY
from book_ocr.contracts.references import BookReferences
from book_ocr.recovery.publication.projection.spans import Fragment, assemble
from book_ocr.recovery.publication.projection.write import ProjectedDocument, write_document

FIXTURE_SOURCE = "fixture.pdf"
_SHA256 = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, slots=True)
class PageFragment:
    """One planted block with a one-based PDF page and an id usable in marker tokens."""

    page: int
    block_id: str
    text: str
    gap_before: str = ""


def write_projected_document(
    out_dir: Path,
    fragments: Sequence[PageFragment],
    *,
    doc_id: str = "fixture.md",
    licence: str = LOCAL_ONLY,
    language: str = "en",
    source: str = FIXTURE_SOURCE,
    source_sha256: str | None = None,
) -> Path:
    """Write one fixture document and its citation, reference, and metadata sidecars.

    ``source`` and ``source_sha256`` bind the document to a source PDF the way a real projection
    is bound to its scan: the citation sidecar's ``source`` and ``diagnostics.source_sha256``, and
    the metadata's payload digest. Without a digest the fixture digests its own text.
    """
    name = Path(doc_id)
    if name.name != doc_id or name.suffix != ".md":
        raise ValueError("doc_id must be a Markdown filename")
    if source_sha256 is not None and not _SHA256.fullmatch(source_sha256):
        raise ValueError("source_sha256 must be 64 lowercase hex digits")
    rendered = assemble(
        [
            Fragment(
                page=item.page,
                text=item.text,
                block_id=item.block_id,
                region=None,
                anchor=item.block_id,
                vault_file=doc_id,
                gap_before=item.gap_before,
            )
            for item in fragments
        ]
    )
    references = BookReferences(
        doc_id=doc_id, grammar="fixture", technical_blocks=[]
    ).model_dump_json(indent=2)
    write_document(
        out_dir,
        ProjectedDocument(name.stem, rendered.text, rendered.pages, name.stem, "fixture"),
        doc_id=doc_id,
        revision=None,
        licence=licence,
        language=language,
        source=source,
        digest=source_sha256 or sha256(rendered.text.encode("utf-8")).hexdigest(),
        run_id="fixture",
        captured="2026-01-01T00:00:00Z",
        references=references + "\n",
    )
    return out_dir / doc_id
