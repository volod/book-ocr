"""The knowledge package a consumer imports: its manifest and its review summary.

A package is one directory or one ZIP holding `manifest.json`, the projected corpus under
`corpus/` with its scan condition, publication history, and segmentation descriptors, the
ontology, SKOS, mapping, and graph records under `ontology/`, `review/summary.json`, and the
identity and anchors records under `identity/`. The manifest names every other member with its
SHA-256 and size, so a reader verifies the package before it trusts a member. The same complete
inputs -- run, options, and previous history -- give the same bytes, which keeps a consumer's
snapshot identity stable across republication and resume.

The manifest pins the registry snapshot its keys were derived under.
"""

from collections.abc import Iterable
from typing import Final, Literal, Self

from kn_ontology.contracts.graph import LANGUAGE_TAG
from kn_ontology.contracts.taxonomy import SHA256_PATTERN
from pydantic import Field, model_validator

from book_ocr.contracts.base import (
    SCHEMA_ID_PATTERN,
    SEMANTIC_VERSION_PATTERN,
    ArtifactContract,
    StrictRow,
)
from book_ocr.contracts.identity import IdentityLevel
from book_ocr.contracts.markers import MARKER_REASONS
from book_ocr.contracts.projection import RedistributionClass

PACKAGE_SCHEMA_ID: Final = "book-ocr.knowledge-package"
PACKAGE_SCHEMA_VERSION: Final = "3.0.0"
SUMMARY_SCHEMA_ID: Final = "book-ocr.review-summary"
SUMMARY_SCHEMA_VERSION: Final = "1.0.0"
MANIFEST_NAME: Final = "manifest.json"
# Relative POSIX segments that each start with a letter or digit: no root, no `..`, no backslash.
MEMBER_PATH_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)*$"

MemberRole = Literal[
    "document",
    "citations",
    "references",
    "metadata",
    "ontology",
    "skos",
    "mappings",
    "graph",
    "review-summary",
    "scan-condition",
    "identity",
    "anchors",
    "publication-history",
    "segmentation",
]


def case_collision(paths: Iterable[str]) -> tuple[str, str] | None:
    """The first two paths that one file name holds on a case-insensitive file system."""
    seen: dict[str, str] = {}
    for path in paths:
        other = seen.setdefault(path.casefold(), path)
        if other != path:
            return other, path
    return None


class ContractDigest(StrictRow):
    """A contract a member validates as, by the SHA-256 of its published JSON Schema."""

    schema_id: str = Field(pattern=SCHEMA_ID_PATTERN)
    schema_version: str = Field(pattern=SEMANTIC_VERSION_PATTERN)
    sha256: str = Field(pattern=SHA256_PATTERN)


class PackageSource(StrictRow):
    """The scanned PDF, and how many of its pages the run read: a pilot covers only a few."""

    sha256: str = Field(pattern=SHA256_PATTERN)
    page_count: int = Field(ge=1)
    run_page_count: int = Field(ge=1)

    @model_validator(mode="after")
    def _run_within_source(self) -> Self:
        if self.run_page_count > self.page_count:
            raise ValueError("a run cannot read more pages than its source has")
        return self


class PackageSettings(StrictRow):
    """The projection options every member was built with. Files are named by their digest."""

    section_cap: int = Field(ge=1)
    slug: str = Field(min_length=1)
    reference_grammar_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)
    candidate_config_sha256: str | None = Field(default=None, pattern=SHA256_PATTERN)


class PackageIdentity(StrictRow):
    """The book the package holds, as the run's identity record names it."""

    citation: str = Field(min_length=1)
    level: IdentityLevel
    folder_name: str = Field(min_length=1)
    primary_isbn: str | None = None
    text_key: list[str] = Field(default_factory=list)


class PackageMember(StrictRow):
    """One file of the package other than the manifest."""

    path: str = Field(pattern=MEMBER_PATH_PATTERN)
    role: MemberRole
    sha256: str = Field(pattern=SHA256_PATTERN)
    size_bytes: int = Field(ge=0)
    schema_id: str | None = Field(default=None, pattern=SCHEMA_ID_PATTERN)


class KnowledgePackageManifest(ArtifactContract):
    """`manifest.json`: the package's identity, provenance, rights, and member digests."""

    schema_id: Literal["book-ocr.knowledge-package"] = PACKAGE_SCHEMA_ID
    schema_version: Literal["3.0.0"] = PACKAGE_SCHEMA_VERSION
    kind: Literal["book-ocr-knowledge-package"] = "book-ocr-knowledge-package"
    book_ocr_version: str = Field(min_length=1)
    kn_ontology_version: str = Field(min_length=1)
    contracts: list[ContractDigest] = Field(min_length=1)
    # The merged kind registry every key in the package was derived under.
    key_registry_sha256: str = Field(pattern=SHA256_PATTERN)
    source: PackageSource
    licence: RedistributionClass
    language: str = Field(pattern=LANGUAGE_TAG)
    run_id: str = Field(min_length=1)
    captured_at: str = Field(min_length=1)
    settings: PackageSettings
    identity: PackageIdentity
    members: list[PackageMember] = Field(min_length=1)

    @model_validator(mode="after")
    def _members_are_listed_once(self) -> Self:
        paths = [member.path for member in self.members]
        if paths != sorted(set(paths)):
            raise ValueError("package members must be listed once, in path order")
        clash = case_collision([MANIFEST_NAME, *paths])
        if clash:
            raise ValueError(f"package members {clash[0]} and {clash[1]} differ only by case")
        if MANIFEST_NAME in paths:
            raise ValueError("the manifest does not list itself")
        known = {(item.schema_id, item.schema_version) for item in self.contracts}
        if len(known) != len(self.contracts):
            raise ValueError("a contract is listed twice")
        ids = {schema_id for schema_id, _ in known}
        if any(item.schema_id is not None and item.schema_id not in ids for item in self.members):
            raise ValueError("a member names a contract the manifest does not list")
        return self


class SummaryPage(StrictRow):
    """One PDF page with a queued span or an open marker in the package corpus."""

    pdf_page: int = Field(ge=1)
    queue_entries: int = Field(ge=0)
    open_entries: int = Field(ge=0)
    markers: dict[str, int] = Field(default_factory=dict)


class BookReviewSummary(ArtifactContract):
    """`review/summary.json`: what is still uncertain, per page, at packaging time.

    A large open count is a quality result for the consumer to weigh, never a silent drop: every
    open marker counted here is a marker token in the package corpus.
    """

    schema_id: Literal["book-ocr.review-summary"] = SUMMARY_SCHEMA_ID
    schema_version: Literal["1.0.0"] = SUMMARY_SCHEMA_VERSION
    kind: Literal["book-ocr-review-summary"] = "book-ocr-review-summary"
    source_sha256: str = Field(pattern=SHA256_PATTERN)
    licence: RedistributionClass
    queue_entries: int = Field(ge=0)
    open_entries: int = Field(ge=0)
    open_mappings: int = Field(ge=0)
    open_flags: int = Field(ge=0)
    markers: dict[str, int] = Field(default_factory=dict)
    pages: list[SummaryPage] = Field(default_factory=list)

    @model_validator(mode="after")
    def _counts_agree(self) -> Self:
        rows = [self.markers, *(page.markers for page in self.pages)]
        if any(reason not in MARKER_REASONS for row in rows for reason in row):
            raise ValueError("a marker count names an unknown reason")
        numbers = [page.pdf_page for page in self.pages]
        if numbers != sorted(set(numbers)):
            raise ValueError("summary pages must be listed once, in page order")
        if self.queue_entries != sum(page.queue_entries for page in self.pages):
            raise ValueError("queued entries do not add up over the pages")
        if self.open_entries != sum(page.open_entries for page in self.pages):
            raise ValueError("open entries do not add up over the pages")
        totals: dict[str, int] = {}
        for page in self.pages:
            for reason, count in page.markers.items():
                totals[reason] = totals.get(reason, 0) + count
        if totals != self.markers:
            raise ValueError("marker counts do not add up over the pages")
        return self
