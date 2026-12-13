"""The identity of one recovered result: its citation, the evidence behind it, and its text key.

`metadata/document_identity.json` names the book a run recovered, in a fixed author-date
citation, with every bibliographic value tied to the page that shows it or the person who
declared it. `metadata/content_anchors.json` lists the anchor hashes the text key comes from,
so two results can be compared in full. An agent's answer to the assisted identification
prompt is an `IdentityProposal` (`identity_proposal.py`).
"""

import re
from typing import Final, Literal, Self

from pydantic import Field, model_validator

from book_ocr.contracts.base import ArtifactContract, StrictRow

IDENTITY_SCHEMA_ID: Final = "book-ocr.document-identity"
ANCHORS_SCHEMA_ID: Final = "book-ocr.content-anchors"
DECLARATIONS_SCHEMA_ID: Final = "book-ocr.identity-declarations"
IDENTITY_SCHEMA_VERSION: Final = "1.0.0"

IdentityLevel = Literal["isbn", "title", "content", "scan"]
IDENTITY_LEVELS: tuple[IdentityLevel, ...] = ("isbn", "title", "content", "scan")
Provenance = Literal["rule", "local-model", "agent", "agent-image", "operator", "adopted"]
PROVENANCES: tuple[Provenance, ...] = (
    "rule",
    "local-model",
    "agent",
    "agent-image",
    "operator",
    "adopted",
)
CreatorRole = Literal["author", "editor", "organization"]
CREATOR_ROLES: tuple[CreatorRole, ...] = ("author", "editor", "organization")
FieldName = Literal["title", "subtitle", "creators", "edition", "year", "publisher", "isbn"]
FIELD_NAMES: tuple[FieldName, ...] = (
    "title",
    "subtitle",
    "creators",
    "edition",
    "year",
    "publisher",
    "isbn",
)
RelationKind = Literal[
    "same-scan",
    "same-edition",
    "conflict",
    "same-text",
    "part-of",
    "contains",
    "other-edition",
    "unrelated",
    "uncertain",
]
_SHA = r"^[0-9a-f]{64}$"
_TOKEN = r"^[0-9a-f]{8}$"
_ANCHOR = re.compile(r"[0-9a-f]{16}")
_ISBN13 = r"^97[89][0-9]{10}$"


class Evidence(StrictRow):
    """Where a value was read: a PDF page and block, and the text quoted from it."""

    pdf_page: int | None = Field(default=None, ge=1)
    block_id: str | None = None
    quote: str = ""


class FieldValue(StrictRow):
    """One bibliographic value as printed, normalized, and where it came from."""

    value: str = Field(min_length=1)
    normalized: str = Field(min_length=1)
    provenance: Provenance
    evidence: list[Evidence] = Field(default_factory=list)
    note: str = ""

    @model_validator(mode="after")
    def _evidence_or_person(self) -> Self:
        if not self.evidence and self.provenance not in ("operator", "adopted"):
            raise ValueError("a value read from the scan must cite the page that shows it")
        return self


class Creator(StrictRow):
    """One author, editor, or organization, with the family name the citation uses."""

    name: str = Field(min_length=1)
    family: str = Field(min_length=1)
    given: str = ""
    role: CreatorRole
    provenance: Provenance
    evidence: list[Evidence] = Field(default_factory=list)


class Bibliographic(StrictRow):
    """The fields a citation is written from. A field without evidence is absent."""

    title: FieldValue | None = None
    subtitle: FieldValue | None = None
    creators: list[Creator] = Field(default_factory=list)
    edition: FieldValue | None = None
    year: FieldValue | None = None
    publisher: FieldValue | None = None
    isbns: list[FieldValue] = Field(default_factory=list)
    primary_isbn: str | None = Field(default=None, pattern=_ISBN13)
    language: str = Field(min_length=1)

    @model_validator(mode="after")
    def _primary_is_listed(self) -> Self:
        listed = {isbn.normalized for isbn in self.isbns}
        if self.primary_isbn is not None and self.primary_isbn not in listed:
            raise ValueError("the primary ISBN must be one of the listed ISBNs")
        return self


class RejectedCandidate(StrictRow):
    """A value that was found and not used, and why."""

    field: FieldName
    value: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)


class KeyToken(StrictRow):
    """One text-key token, the normalized passage it hashes, and the page that holds it."""

    token: str = Field(pattern=_TOKEN)
    passage: str = Field(min_length=1)
    pdf_page: int = Field(ge=1)
    printed: str | None = None


class TextKey(StrictRow):
    """The text key and the measurements behind it; no tokens when the text is too short."""

    shingle_words: int = Field(ge=1)
    sample_rate: int = Field(ge=1)
    words: int = Field(ge=0)
    anchors: int = Field(ge=0)
    tokens: list[KeyToken] = Field(default_factory=list)


class IdentityScan(StrictRow):
    """The scan this result recovered, or the merged PDF it was built from."""

    source_sha256: str = Field(pattern=_SHA)
    checksum: str = Field(pattern=_TOKEN)
    merged: bool
    pdf_pages: int = Field(ge=1)
    printed: list[str] = Field(default_factory=list)
    repeated_pages: int = Field(ge=0)


class DerivedFrom(StrictRow):
    """One input of a merged result."""

    citation: str = Field(min_length=1)
    source_sha256: str = Field(pattern=_SHA)


class DocumentIdentity(ArtifactContract):
    """`metadata/document_identity.json`: the citation of one result and its evidence."""

    schema_id: Literal["book-ocr.document-identity"] = IDENTITY_SCHEMA_ID
    schema_version: Literal["1.0.0"] = IDENTITY_SCHEMA_VERSION
    kind: Literal["book-ocr-document-identity"] = "book-ocr-document-identity"
    run_id: str = Field(min_length=1)
    source_sha256: str = Field(pattern=_SHA)
    citation: str = Field(min_length=1)
    level: IdentityLevel
    folder_name: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    first_heading: str = ""
    bibliographic: Bibliographic
    rejected: list[RejectedCandidate] = Field(default_factory=list)
    text_key: TextKey
    scan: IdentityScan
    derived_from: list[DerivedFrom] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    inputs: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _level_matches_evidence(self) -> Self:
        if self.scan.source_sha256 != self.source_sha256:
            raise ValueError("the identity's scan is another source")
        expected = _level(self.bibliographic, self.text_key)
        if self.level != expected:
            raise ValueError(f"identification level {self.level} does not match its evidence")
        return self


def _level(bibliographic: Bibliographic, text_key: TextKey) -> IdentityLevel:
    if bibliographic.primary_isbn is not None:
        return "isbn"
    if bibliographic.title is not None:
        return "title"
    return "content" if text_key.tokens else "scan"


def identity_level(bibliographic: Bibliographic, text_key: TextKey) -> IdentityLevel:
    """The level a record with this evidence carries."""
    return _level(bibliographic, text_key)


class ContentAnchors(ArtifactContract):
    """`metadata/content_anchors.json`: every anchor hash of the result's reliable text."""

    schema_id: Literal["book-ocr.content-anchors"] = ANCHORS_SCHEMA_ID
    schema_version: Literal["1.0.0"] = IDENTITY_SCHEMA_VERSION
    kind: Literal["book-ocr-content-anchors"] = "book-ocr-content-anchors"
    source_sha256: str = Field(pattern=_SHA)
    shingle_words: int = Field(ge=1)
    sample_rate: int = Field(ge=1)
    anchors: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _sorted_hex(self) -> Self:
        if self.anchors != sorted(set(self.anchors)):
            raise ValueError("anchors are listed once, in order")
        if not all(_ANCHOR.fullmatch(anchor) for anchor in self.anchors):
            raise ValueError("an anchor is sixteen hex digits")
        return self


class IdentityDeclarations(ArtifactContract):
    """`identity/declared.json`: values a person declared, accepted, or adopted, and fields
    they cleared. They override what the rules and the local model read, and survive every
    recomputation of the identity."""

    schema_id: Literal["book-ocr.identity-declarations"] = DECLARATIONS_SCHEMA_ID
    schema_version: Literal["1.0.0"] = IDENTITY_SCHEMA_VERSION
    kind: Literal["book-ocr-identity-declarations"] = "book-ocr-identity-declarations"
    title: FieldValue | None = None
    subtitle: FieldValue | None = None
    creators: list[Creator] | None = None
    edition: FieldValue | None = None
    year: FieldValue | None = None
    publisher: FieldValue | None = None
    isbn: FieldValue | None = None
    cleared: list[FieldName] = Field(default_factory=list)

    @model_validator(mode="after")
    def _isbn_is_valid(self) -> Self:
        if self.isbn is not None and re.fullmatch(_ISBN13, self.isbn.normalized) is None:
            raise ValueError("a declared ISBN is normalized to 13 digits")
        return self
