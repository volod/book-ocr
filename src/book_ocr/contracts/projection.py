"""The corpus projection's file contract: what a consumer finds beside each projected document.

A projection directory holds one Markdown file per content part, named by its `book` document key
plus `.md`, and beside each `<key>.md`:

- `<key>.citations.json` -- a `PdfCitations` record: the PDF page every character range came
  from, with the ledger blocks inside it. The record follows the page-citation sidecar of a PDF
  text lane, so a consumer that already cites PDF pages reads a recovered book unchanged.
- `<key>.md.references.json` -- a `BookReferences` record (`contracts.references`): the printed
  citations, index lines, and hierarchy place of the document.
- `<key>.md.metadata.json` -- governance: the document, part, and publication keys, the declared
  redistribution class as `licence`, language, source digest, run id, and capture time.

Beside the documents, once per source, are `scan-condition-<source-sha256>.json`,
`publication-history-<source-sha256>.json` (`contracts.publication`), and one
`segmentation-<sha256>.json` (`contracts.segmentation`) per segmentation the history names.

Every file is UTF-8 without a byte order mark, with line-feed line endings and a final line feed.
Offsets count Unicode scalar values of the decoded file, front matter included.

Unresolved text is a `contracts.markers` token, never prose.
"""

from typing import Final, Literal, Self

from kn_ontology.contracts.vocabulary import (
    LOCAL_ONLY as LOCAL_ONLY,
)
from kn_ontology.contracts.vocabulary import (
    REDISTRIBUTABLE as REDISTRIBUTABLE,
)
from kn_ontology.contracts.vocabulary import (
    REDISTRIBUTION_CLASSES as REDISTRIBUTION_CLASSES,
)
from kn_ontology.contracts.vocabulary import (
    RedistributionClass as RedistributionClass,
)
from pydantic import ConfigDict, Field, model_validator

from book_ocr.contracts.base import ArtifactContract, JsonObject, StrictRow
from book_ocr.contracts.keys import (
    DOCUMENT_KEY_PATTERN,
    document_file_name,
    require_document_key,
)

BOOK_OCR_PARSER: Final = "book-ocr"
CITATION_SUFFIX = ".citations.json"
REFERENCE_SIDECAR_SUFFIX = ".references.json"
SOURCE_METADATA_SUFFIX = ".metadata.json"
CITATIONS_SCHEMA_ID: Final = "llb.pdf-citations"
CITATIONS_SCHEMA_VERSION: Final = "2.0.0"


# The published schema's form of the rule below: book-ocr's own records name a document key.
_KEYED_DOCUMENT: Final[JsonObject] = {
    "if": {"properties": {"parser": {"const": BOOK_OCR_PARSER}}},
    "then": {"properties": {"doc_id": {"pattern": DOCUMENT_KEY_PATTERN}}},
}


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
    """`<stem>.citations.json`: the PDF page a projected character offset came from.

    ``doc_id`` is the document's `book` key in every record book-ocr's projection writes. A record
    another parser wrote, such as a baseline text lane, names its document by its own file name.
    """

    model_config = ConfigDict(json_schema_extra={"allOf": [_KEYED_DOCUMENT]})

    schema_id: Literal["llb.pdf-citations"]
    schema_version: Literal["2.0.0"]
    kind: Literal["pdf-citations"]
    source: str = Field(min_length=1)
    doc_id: str = Field(min_length=1)
    parser: str = Field(min_length=1)
    diagnostics: JsonObject = Field(default_factory=dict)
    pages: list[PdfPageCitationRecord] = Field(default_factory=list)

    @model_validator(mode="after")
    def _projected_document_is_keyed(self) -> Self:
        if self.parser == BOOK_OCR_PARSER:
            require_document_key(self.doc_id)
        return self

    @property
    def document_name(self) -> str:
        """The file beside this record that its offsets count in."""
        return document_file_name(self.doc_id) if self.parser == BOOK_OCR_PARSER else self.doc_id
