"""The publication history of one scan: which text each document part held, and in what order.

One record holds one named history. It lists every document part the history ever published, every
publication with its predecessor, and the publications that are current. A text that returns to an
earlier version is a new publication of the same revision, so three publications can name two
revisions and each still has one predecessor.

The record refuses a key its recipe does not give, a predecessor it does not hold or that belongs
to another part, two publications with one predecessor, and a part without exactly one first
publication. A changed segmentation adds parts; `continuity` relates each to the earlier parts it
shares blocks with, and a new part never takes their history.
"""

from collections.abc import Callable
from typing import Final, Literal, Self

from kn_ontology.contracts.taxonomy import SHA256_PATTERN
from pydantic import Field, model_validator

from book_ocr.contracts.base import ArtifactContract, StrictRow
from book_ocr.contracts.keys import (
    DOCUMENT_KEY_PATTERN,
    PART_KEY_PATTERN,
    PUBLICATION_KEY_PATTERN,
    part_identity,
    publication_identity,
    revision_identity,
)

HISTORY_SCHEMA_ID: Final = "book-ocr.publication-history"
HISTORY_SCHEMA_VERSION: Final = "1.0.0"
HISTORY_NAME_PATTERN: Final = r"^publication-history-[0-9a-f]{64}\.json$"
# A producer's name for one history, such as `book-ocr:main`.
HISTORY_ID_PATTERN: Final = r"^[a-z0-9]+(?:[.:_-][a-z0-9]+)*$"

ContinuityRelation = Literal["same-blocks", "shares-blocks"]


def history_name(source_sha256: str) -> str:
    """The record's file name for the source PDF with this SHA-256."""
    return f"publication-history-{source_sha256}.json"


class DocumentPart(StrictRow):
    """One content part under one segmentation, and the key its recipe gives."""

    document: str = Field(pattern=PART_KEY_PATTERN)
    segmentation_sha256: str = Field(pattern=SHA256_PATTERN)
    node_id: str = Field(min_length=1)
    part_index: int = Field(ge=0)


class Publication(StrictRow):
    """One revision's place in its part's history."""

    publication: str = Field(pattern=PUBLICATION_KEY_PATTERN)
    document: str = Field(pattern=PART_KEY_PATTERN)
    revision: str = Field(pattern=DOCUMENT_KEY_PATTERN)
    text_sha256: str = Field(pattern=SHA256_PATTERN)
    previous: str | None = Field(default=None, pattern=PUBLICATION_KEY_PATTERN)


class Continuity(StrictRow):
    """A new part and an earlier part of another segmentation that holds the same blocks."""

    document: str = Field(pattern=PART_KEY_PATTERN)
    continues: str = Field(pattern=PART_KEY_PATTERN)
    relation: ContinuityRelation


class PublicationHistory(ArtifactContract):
    """`publication-history-<source-sha256>.json`: every publication of one named history."""

    schema_id: Literal["book-ocr.publication-history"] = HISTORY_SCHEMA_ID
    schema_version: Literal["1.0.0"] = HISTORY_SCHEMA_VERSION
    kind: Literal["book-ocr-publication-history"] = "book-ocr-publication-history"
    source_sha256: str = Field(pattern=SHA256_PATTERN)
    history_id: str = Field(pattern=HISTORY_ID_PATTERN)
    # The segmentation of the current documents.
    segmentation_sha256: str = Field(pattern=SHA256_PATTERN)
    parts: list[DocumentPart] = Field(min_length=1)
    # Each publication follows the one it names as its predecessor.
    publications: list[Publication] = Field(min_length=1)
    continuity: list[Continuity] = Field(default_factory=list)
    # The publications of the documents a reader finds now, in reading order.
    current: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _history_is_sound(self) -> Self:
        checks: tuple[Callable[[PublicationHistory], str], ...] = (
            _part_problem,
            _publication_problem,
            _chain_problem,
            _current_problem,
            _continuity_problem,
        )
        for check in checks:
            problem = check(self)
            if problem:
                raise ValueError(problem)
        return self

    def heads(self) -> dict[str, Publication]:
        """The latest publication of each part, by part key."""
        return {row.document: row for row in self.publications}

    def current_publications(self) -> list[Publication]:
        """The rows of the documents a reader finds now, in reading order."""
        rows = {row.publication: row for row in self.publications}
        return [rows[key] for key in self.current]


def _part_problem(record: PublicationHistory) -> str:
    if len({part.document for part in record.parts}) != len(record.parts):
        return "a document part is listed twice"
    for part in record.parts:
        found = part_identity(
            record.source_sha256, part.segmentation_sha256, part.node_id, part.part_index
        )
        if found.text != part.document:
            return f"part key {part.document} does not match its recipe"
    return ""


def _publication_problem(record: PublicationHistory) -> str:
    if len({row.publication for row in record.publications}) != len(record.publications):
        return "a publication is listed twice"
    for row in record.publications:
        if revision_identity(row.document, row.text_sha256).text != row.revision:
            return f"revision {row.revision} does not belong to part {row.document}"
        found = publication_identity(row.document, record.history_id, row.revision, row.previous)
        if found.text != row.publication:
            return f"publication {row.publication} does not match its recipe in {record.history_id}"
    return ""


def _chain_problem(record: PublicationHistory) -> str:
    """One first publication and one head per part, and every predecessor listed before it."""
    listed: dict[str, Publication] = {}
    followed: set[str] = set()
    rooted: set[str] = set()
    for row in record.publications:
        if row.previous is None:
            if row.document in rooted:
                return f"part {row.document} has two first publications"
            rooted.add(row.document)
        elif row.previous not in listed:
            return f"publication {row.publication} names a predecessor this history does not hold"
        elif listed[row.previous].document != row.document:
            return f"publication {row.publication} names a predecessor from another part"
        elif row.previous in followed:
            return f"two publications claim the predecessor {row.previous}"
        else:
            followed.add(row.previous)
        listed[row.publication] = row
    if rooted != {part.document for part in record.parts}:
        return "every part, and no other, has a first publication"
    return ""


def _current_problem(record: PublicationHistory) -> str:
    segmentations = {part.document: part.segmentation_sha256 for part in record.parts}
    heads = {row.publication: row.document for row in record.heads().values()}
    if len(set(record.current)) != len(record.current):
        return "a current publication is listed twice"
    for key in record.current:
        if key not in heads:
            return f"current publication {key} is not the head of its part"
        if segmentations[heads[key]] != record.segmentation_sha256:
            return f"current publication {key} belongs to another segmentation"
    return ""


def _continuity_problem(record: PublicationHistory) -> str:
    order = {part.document: index for index, part in enumerate(record.parts)}
    segmentations = {part.document: part.segmentation_sha256 for part in record.parts}
    pairs = [(row.document, row.continues) for row in record.continuity]
    if len(set(pairs)) != len(pairs):
        return "a continuity relation is listed twice"
    for new, old in pairs:
        if new not in order or old not in order:
            return "a continuity relation names a part this history does not hold"
        if segmentations[new] == segmentations[old] or order[old] >= order[new]:
            return "a continuity relation joins a part to an earlier segmentation's part"
    return ""
