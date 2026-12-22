"""Serialize one projected document and its citation and metadata sidecars.

A document's text never changes under its key, so a file that already holds other bytes is a
conflict and is never overwritten. The metadata sidecar names the document's current publication.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from book_ocr.contracts.keys import DOCUMENT_SUFFIX, document_file_name
from book_ocr.contracts.projection import (
    BOOK_OCR_PARSER,
    CITATION_SUFFIX,
    CITATIONS_SCHEMA_ID,
    CITATIONS_SCHEMA_VERSION,
    REFERENCE_SIDECAR_SUFFIX,
    SOURCE_METADATA_SUFFIX,
    PdfCitations,
    PdfPageCitationRecord,
)
from book_ocr.contracts.publication import Publication, PublicationHistory, history_name
from book_ocr.contracts.scan_condition import ScanCondition, scan_condition_name
from book_ocr.contracts.segmentation import (
    Segmentation,
    segmentation_bytes,
    segmentation_name,
    segmentation_sha256,
)
from book_ocr.recovery.publication.projection.constants import SOURCE_SYSTEM
from book_ocr.recovery.publication.projection.front import blank_front
from book_ocr.recovery.publication.projection.spans import PageSpan
from book_ocr.support.fsutil import write_record


@dataclass(frozen=True, slots=True)
class ProjectedDocument:
    """One content file's text, the pages it cites, and its part of the segmentation.

    The text opens with front matter naming the document, and the recovered text starts at
    ``text_start``; ``recovered`` is the text with the front matter blanked, for scanners.
    """

    text: str
    pages: tuple[PageSpan, ...]
    stem: str
    node_id: str
    part_index: int
    text_start: int = 0
    extended_name: str = ""

    @property
    def recovered(self) -> str:
        return blank_front(self.text, self.text_start)


@dataclass(frozen=True, slots=True)
class DocumentIdentityFields:
    """What the metadata sidecar says about the book the document belongs to."""

    citation: str
    level: str
    text_key: tuple[str, ...]


def write_document(
    out_dir: Path,
    item: ProjectedDocument,
    *,
    publication: Publication,
    licence: str,
    language: str,
    source: str,
    digest: str,
    run_id: str,
    captured: str,
    references: str,
    identity: DocumentIdentityFields | None = None,
) -> Path:
    """Write the document, its citations, its references, and its metadata; return its path."""
    doc_id = publication.revision
    document = out_dir / document_file_name(doc_id)
    if document.is_file() and document.read_bytes() != item.text.encode("utf-8"):
        raise ValueError(f"{document} holds other text than the document its key names")
    write_record(_citations(source, doc_id, digest, item), document.with_suffix(CITATION_SUFFIX))
    write_record(references, _beside(document, REFERENCE_SIDECAR_SUFFIX))
    row = _metadata(publication, licence, language, digest, run_id, captured)
    if identity is not None:
        row.update(_identity_fields(item, identity))
    write_record(_json(row), _beside(document, SOURCE_METADATA_SUFFIX))
    # Ingestion discovers the Markdown file. Make it visible only after its sidecars exist.
    return write_record(item.text, document)


def _beside(document: Path, suffix: str) -> Path:
    return document.with_name(document.name + suffix)


def _json(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _citations(source: str, doc_id: str, digest: str, item: ProjectedDocument) -> str:
    record = PdfCitations(
        schema_id=CITATIONS_SCHEMA_ID,
        schema_version=CITATIONS_SCHEMA_VERSION,
        kind="pdf-citations",
        source=source,
        doc_id=doc_id,
        parser=BOOK_OCR_PARSER,
        diagnostics={"source_sha256": digest, "text_start": item.text_start},
        pages=[_page(page, item.text_start) for page in item.pages],
    )
    return _json(record.model_dump(mode="json"))


def _page(page: PageSpan, text_start: int) -> PdfPageCitationRecord:
    # The first page span also holds the front matter; its text, and its count, start after it.
    return PdfPageCitationRecord(
        page=page.page,
        char_start=page.char_start,
        char_end=page.char_end,
        text_start=max(page.char_start, text_start),
        text_end=page.char_end,
        n_chars=page.char_end - max(page.char_start, text_start),
        parser=BOOK_OCR_PARSER,
        blocks=list(page.blocks),
    )


def _metadata(
    publication: Publication,
    licence: str,
    language: str,
    digest: str,
    run_id: str,
    captured: str,
) -> dict[str, object]:
    row: dict[str, object] = {
        "acquisition_run_id": run_id,
        "capture_id": digest,
        "capture_time": captured,
        "document_key": publication.revision,
        "document_part": publication.document,
        "language": language,
        "licence": licence,
        "payload_digest": digest,
        "publication": publication.publication,
        "source_system": SOURCE_SYSTEM,
        "source_uri": f"urn:sha256:{digest}",
    }
    if publication.previous is not None:
        row["previous_publication"] = publication.previous
    return row


def _identity_fields(
    item: ProjectedDocument, identity: DocumentIdentityFields
) -> dict[str, object]:
    return {
        "document_citation": identity.citation,
        "extended_name": item.extended_name,
        "identity_level": identity.level,
        "text_key": list(identity.text_key),
    }


def write_scan_condition(out_dir: Path, record: ScanCondition) -> Path:
    """Write the source's scan-condition record beside the documents; return its path.

    The name carries the source digest, so books projected into one directory keep their own.
    """
    path = out_dir / scan_condition_name(record.source_sha256)
    return write_record(_json(record.model_dump(mode="json")), path)


def write_history(out_dir: Path, history: PublicationHistory) -> Path:
    """Write the source's publication history beside the documents it names."""
    path = out_dir / history_name(history.source_sha256)
    return write_record(_json(history.model_dump(mode="json")), path)


def write_segmentation(out_dir: Path, record: Segmentation) -> Path:
    """Write one segmentation descriptor under its digest, in its canonical bytes."""
    path = out_dir / segmentation_name(segmentation_sha256(record))
    return write_record(segmentation_bytes(record).decode("ascii"), path)


def redeclare_licence(out_dir: Path, source_sha256: str, licence: str) -> int:
    """Record ``licence`` on every document of this source and change nothing else.

    The class belongs to the source, so the latest declaration governs every revision a consumer
    can still read, including the ones this projection did not rewrite. Returns how many changed.
    """
    changed = 0
    for path in sorted(out_dir.glob(f"*{DOCUMENT_SUFFIX}{SOURCE_METADATA_SUFFIX}")):
        row = _source_row(path, source_sha256)
        if row is not None and row.get("licence") != licence:
            write_record(_json({**row, "licence": licence}), path)
            changed += 1
    return changed


def _source_row(path: Path, source_sha256: str) -> dict[str, object] | None:
    """The metadata at ``path`` when it is a book-ocr document of this source."""
    try:
        row = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(row, dict) or row.get("source_system") != SOURCE_SYSTEM:
        return None
    return row if row.get("payload_digest") == source_sha256 else None
