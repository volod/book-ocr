"""The segmentation descriptor: which source blocks each content part of one scan holds.

A document part's key covers the SHA-256 of this record, so a corrected text that keeps the
assignment keeps every part key, and any other assignment names new parts. The record holds block
identities and split boundaries only: no recovered text, citation, licence, or run metadata.

The digest covers the exact member bytes, which `segmentation_bytes` gives: sorted keys, no
spaces, ASCII escapes, and one line feed. A projection keeps the descriptor of every segmentation
its publication history names, as `segmentation-<sha256>.json`.
"""

import hashlib
import json
from typing import Final, Literal, Self

from kn_ontology.contracts.taxonomy import SHA256_PATTERN
from pydantic import Field, model_validator

from book_ocr.contracts.base import ArtifactContract, StrictRow

SEGMENTATION_SCHEMA_ID: Final = "book-ocr.segmentation"
SEGMENTATION_SCHEMA_VERSION: Final = "1.0.0"
# How the parts were derived. A changed derivation that can move a boundary takes a new value.
DERIVATION: Final = "book-ocr.section-parts/1"
SEGMENTATION_NAME_PATTERN: Final = r"^segmentation-[0-9a-f]{64}\.json$"


class SegmentRun(StrictRow):
    """Blocks in reading order, or one split paragraph's blocks and the characters kept of it.

    ``char_start`` and ``char_end`` are offsets into the joined paragraph, in Unicode scalar
    values; a run without them holds its blocks whole.
    """

    blocks: list[str] = Field(min_length=1)
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _cut_has_both_ends(self) -> Self:
        if (self.char_start is None) != (self.char_end is None):
            raise ValueError("a split boundary needs both ends")
        if (
            self.char_start is not None
            and self.char_end is not None
            and self.char_end <= self.char_start
        ):
            raise ValueError("a split boundary is empty")
        return self


class SegmentPart(StrictRow):
    """One content part: its structure node, its ordinal in that node, and its blocks."""

    node_id: str = Field(min_length=1)
    part_index: int = Field(ge=0)
    runs: list[SegmentRun] = Field(default_factory=list)


class Segmentation(ArtifactContract):
    """`segmentation-<sha256>.json`: every content part of one scan, in reading order."""

    schema_id: Literal["book-ocr.segmentation"] = SEGMENTATION_SCHEMA_ID
    schema_version: Literal["1.0.0"] = SEGMENTATION_SCHEMA_VERSION
    kind: Literal["book-ocr-segmentation"] = "book-ocr-segmentation"
    source_sha256: str = Field(pattern=SHA256_PATTERN)
    derivation: Literal["book-ocr.section-parts/1"] = DERIVATION
    parts: list[SegmentPart] = Field(min_length=1)

    @model_validator(mode="after")
    def _indexes_count_from_zero(self) -> Self:
        if [part.part_index for part in self.parts] != part_indexes(
            [part.node_id for part in self.parts]
        ):
            raise ValueError("part indexes must count from zero within each node, in order")
        return self


def part_indexes(node_ids: list[str]) -> list[int]:
    """The part number of each content part inside its structure node, in reading order."""
    counts: dict[str, int] = {}
    indexes: list[int] = []
    for node_id in node_ids:
        part = counts.get(node_id, 0)
        counts[node_id] = part + 1
        indexes.append(part)
    return indexes


def segmentation_bytes(record: Segmentation) -> bytes:
    """The one serialization of a descriptor, which its digest covers."""
    payload = record.model_dump(mode="json", exclude_none=True)
    text = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return (text + "\n").encode("ascii")


def segmentation_sha256(record: Segmentation) -> str:
    """The digest that keys every part of this segmentation."""
    return hashlib.sha256(segmentation_bytes(record)).hexdigest()


def segmentation_name(digest: str) -> str:
    """The descriptor's file name for its digest."""
    return f"segmentation-{digest}.json"
