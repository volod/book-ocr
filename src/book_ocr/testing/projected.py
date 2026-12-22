"""Minimal projected documents for consumer ingestion tests.

A fixture document carries the keys a real projection gives it: its part belongs to a one-part
segmentation of its source, its document key covers that part and its exact text, and its
publication is the first of the main history. Two fixtures with one source and one text differ
by their ``node_id``.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from book_ocr.contracts.projection import LOCAL_ONLY
from book_ocr.contracts.references import BookReferences
from book_ocr.contracts.segmentation import Segmentation, SegmentPart, SegmentRun
from book_ocr.recovery.publication.projection.history import advance
from book_ocr.recovery.publication.projection.identity import identified
from book_ocr.recovery.publication.projection.spans import Fragment, assemble
from book_ocr.recovery.publication.projection.write import ProjectedDocument, write_document

FIXTURE_SOURCE = "fixture.pdf"
FIXTURE_NODE = "book"
_FIXTURE_NOTE = "content/fixture.md"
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
    node_id: str = FIXTURE_NODE,
    licence: str = LOCAL_ONLY,
    language: str = "en",
    source: str = FIXTURE_SOURCE,
    source_sha256: str | None = None,
) -> Path:
    """Write one fixture document and its three sidecars; return the document's path.

    The file name is the document key plus `.md`, as `contracts.keys.document_key` reads it.

    ``source`` and ``source_sha256`` bind the document to a source PDF the way a real projection
    is bound to its scan: the citation sidecar's ``source`` and ``diagnostics.source_sha256``, and
    the metadata's payload digest. Without a digest the fixture digests its own text.
    """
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
                vault_file=_FIXTURE_NOTE,
                gap_before=item.gap_before,
            )
            for item in fragments
        ]
    )
    digest = source_sha256 or sha256(rendered.text.encode("utf-8")).hexdigest()
    segmentation = Segmentation(
        source_sha256=digest,
        parts=[
            SegmentPart(
                node_id=node_id,
                part_index=0,
                runs=[SegmentRun(blocks=[item.block_id for item in fragments])],
            )
        ],
    )
    item = ProjectedDocument(rendered.text, rendered.pages, "fixture", node_id, 0)
    documents = identified([item], segmentation)
    (publication,) = advance(None, segmentation, documents).record.current_publications()
    references = BookReferences(
        doc_id=publication.revision, grammar="fixture", technical_blocks=[]
    ).model_dump_json(indent=2)
    return write_document(
        out_dir,
        item,
        publication=publication,
        licence=licence,
        language=language,
        source=source,
        digest=digest,
        run_id="fixture",
        captured="2026-01-01T00:00:00Z",
        references=references + "\n",
    )
