"""The keys of one projection: its segmentation, its document parts, and their revisions.

A part's key covers the scan, the segmentation descriptor, and the part's place in it. A
document's key covers its part and its exact text. Every key comes from `contracts.keys`; one
ledger refuses two parts or documents that would share a key with different fields.
"""

import hashlib
from dataclasses import dataclass

from kn_ontology.keys import Ledger

from book_ocr.contracts.keys import part_identity, revision_identity
from book_ocr.contracts.publication import DocumentPart
from book_ocr.contracts.segmentation import (
    Segmentation,
    SegmentPart,
    SegmentRun,
    part_indexes,
    segmentation_sha256,
)
from book_ocr.recovery.publication.projection.write import ProjectedDocument
from book_ocr.recovery.publication.vault.constants import FURNITURE_ROLES
from book_ocr.recovery.publication.vault.types import Unit, VaultFile


@dataclass(frozen=True, slots=True)
class IdentifiedDocument:
    """One projected document, its part, and the key and digest its text gives it."""

    item: ProjectedDocument
    part: DocumentPart
    doc_id: str
    text_sha256: str


def text_sha256(text: str) -> str:
    """SHA-256 of the projected document bytes."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def segmentation_of(source_sha256: str, files: list[VaultFile]) -> Segmentation:
    """Which blocks each content file holds, in reading order. Page furniture is left out."""
    node_ids = [file.node.node_id for file in files]
    return Segmentation(
        source_sha256=source_sha256,
        parts=[
            SegmentPart(node_id=node_id, part_index=index, runs=_runs(file.units))
            for node_id, index, file in zip(node_ids, part_indexes(node_ids), files, strict=True)
        ],
    )


def document_part(source_sha256: str, digest: str, node_id: str, part_index: int) -> DocumentPart:
    """One content part of the segmentation with ``digest``, under its key."""
    return DocumentPart(
        document=part_identity(source_sha256, digest, node_id, part_index).text,
        segmentation_sha256=digest,
        node_id=node_id,
        part_index=part_index,
    )


def identified(
    documents: list[ProjectedDocument], segmentation: Segmentation
) -> list[IdentifiedDocument]:
    """Each document with its part under ``segmentation`` and the key its text gives it."""
    ledger = Ledger()
    source, digest = segmentation.source_sha256, segmentation_sha256(segmentation)
    found: list[IdentifiedDocument] = []
    for item in documents:
        part = document_part(source, digest, item.node_id, item.part_index)
        text = text_sha256(item.text)
        revision = revision_identity(part.document, text)
        ledger.admit(part_identity(source, digest, item.node_id, item.part_index))
        ledger.admit(revision)
        found.append(IdentifiedDocument(item, part, revision.text, text))
    return found


def _runs(units: list[Unit]) -> list[SegmentRun]:
    runs: list[SegmentRun] = []
    whole: list[str] = []
    for unit in units:
        if unit.role in FURNITURE_ROLES:
            continue
        blocks = [block.block_id or block.page_id for block in unit.blocks]
        if unit.text_range is None:
            whole.extend(blocks)
            continue
        if whole:
            runs.append(SegmentRun(blocks=whole))
            whole = []
        start, end = unit.text_range
        runs.append(SegmentRun(blocks=blocks, char_start=start, char_end=end))
    if whole:
        runs.append(SegmentRun(blocks=whole))
    return runs
