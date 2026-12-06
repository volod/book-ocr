"""The corpus projection's file contract: what a consumer finds beside each projected document.

A projection directory holds one Markdown file per content node, and beside each `<doc>`:

- `<stem>.citations.json` -- a `PdfCitations` record: the PDF page every character range came
  from, with the ledger blocks inside it. The record follows the page-citation sidecar of a PDF
  text lane, so a consumer that already cites PDF pages reads a recovered book unchanged.
- `<doc>.references.json` -- a `BookReferences` record (`contracts.references`): the printed
  citations, index lines, and hierarchy place of the document.
- `<doc>.metadata.json` -- governance: logical key, revision, the declared redistribution class
  as `licence`, language, source digest, run id, and capture time.

Unresolved text is a `contracts.markers` token, never prose.
"""

from typing import Final, Literal

from pydantic import Field

from book_ocr.contracts.base import ArtifactContract, JsonObject, StrictRow
from book_ocr.knowledge.core.contracts.vocabulary import (
    LOCAL_ONLY as LOCAL_ONLY,
)
from book_ocr.knowledge.core.contracts.vocabulary import (
    REDISTRIBUTABLE as REDISTRIBUTABLE,
)
from book_ocr.knowledge.core.contracts.vocabulary import (
    REDISTRIBUTION_CLASSES as REDISTRIBUTION_CLASSES,
)
from book_ocr.knowledge.core.contracts.vocabulary import (
    RedistributionClass as RedistributionClass,
)

BOOK_OCR_PARSER: Final = "book-ocr"
CITATION_SUFFIX = ".citations.json"
REFERENCE_SIDECAR_SUFFIX = ".references.json"
SOURCE_METADATA_SUFFIX = ".metadata.json"
CITATIONS_SCHEMA_ID: Final = "llb.pdf-citations"
CITATIONS_SCHEMA_VERSION: Final = "1.0.0"


class PdfPageCitationRecord(StrictRow):
    """One PDF page's character range in the projected document."""

    page: int = Field(ge=0)
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    text_start: int = Field(ge=0)
    text_end: int = Field(ge=0)
    n_chars: int = Field(ge=0)
    parser: str = Field(min_length=1)
    blocks: list[JsonObject] = Field(default_factory=list)


class PdfCitations(ArtifactContract):
    """`<stem>.citations.json`: the PDF page a projected character offset came from."""

    schema_id: Literal["llb.pdf-citations"]
    schema_version: Literal["1.0.0"]
    kind: Literal["pdf-citations"]
    source: str = Field(min_length=1)
    doc_id: str = Field(min_length=1)
    parser: str = Field(min_length=1)
    diagnostics: JsonObject = Field(default_factory=dict)
    pages: list[PdfPageCitationRecord] = Field(default_factory=list)
