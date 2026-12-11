"""Serialize one projected document and its citation and metadata sidecars."""

import json
from dataclasses import dataclass
from pathlib import Path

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
from book_ocr.contracts.scan_condition import ScanCondition, scan_condition_name
from book_ocr.recovery.publication.projection.constants import LOGICAL_KEY_FIELD, SOURCE_SYSTEM
from book_ocr.recovery.publication.projection.front import blank_front
from book_ocr.recovery.publication.projection.spans import PageSpan
from book_ocr.support.fsutil import atomic_write_text


@dataclass(frozen=True, slots=True)
class ProjectedDocument:
    """One content file's text, the pages it cites, and its logical key.

    The text opens with front matter naming the document, and the recovered text starts at
    ``text_start``; ``recovered`` is the text with the front matter blanked, for scanners.
    """

    key: str
    text: str
    pages: tuple[PageSpan, ...]
    stem: str
    node_id: str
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
    doc_id: str,
    revision: str | None,
    licence: str,
    language: str,
    source: str,
    digest: str,
    run_id: str,
    captured: str,
    references: str,
    identity: DocumentIdentityFields | None = None,
) -> None:
    """Write the document, its citations, its references, and its metadata."""
    citation = out_dir / Path(doc_id).with_suffix(CITATION_SUFFIX)
    _write(citation, _citations(source, doc_id, digest, item))
    _write(out_dir / f"{doc_id}{REFERENCE_SIDECAR_SUFFIX}", references)
    sidecar = out_dir / f"{doc_id}{SOURCE_METADATA_SUFFIX}"
    row = _metadata(item.key, revision, licence, language, digest, run_id, captured)
    if identity is not None:
        row.update(_identity_fields(item, identity))
    _write(sidecar, json.dumps(row, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    # Ingestion discovers the Markdown file. Make it visible only after its sidecars exist.
    _write(out_dir / doc_id, item.text)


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
    payload = record.model_dump(mode="json")
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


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
    key: str,
    revision: str | None,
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
        LOGICAL_KEY_FIELD: key,
        "language": language,
        "licence": licence,
        "payload_digest": digest,
        "source_system": SOURCE_SYSTEM,
        "source_uri": f"urn:sha256:{digest}",
    }
    if revision:
        row["revision_of"] = revision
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
    payload = record.model_dump(mode="json")
    _write(path, json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return path


def redeclare_licence(out_dir: Path, doc_id: str, licence: str) -> None:
    """Record ``licence`` on an earlier document's metadata and change nothing else."""
    path = out_dir / f"{doc_id}{SOURCE_METADATA_SUFFIX}"
    row = json.loads(path.read_text(encoding="utf-8"))
    row["licence"] = licence
    _write(path, json.dumps(row, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def _write(path: Path, content: str) -> None:
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return
    atomic_write_text(path, content)
