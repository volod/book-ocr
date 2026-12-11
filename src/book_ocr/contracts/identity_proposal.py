"""An agent's answer to the assisted identification prompt: `identity/agent-proposal.json`.

The prompt lists the candidate pages, their images and recovered text, and a digest of that
set. Each proposed value cites one of those PDF pages and quotes the line that prints it. The
digest ties the answer to the pages it read: a proposal for another candidate set is refused.
"""

from typing import Final, Literal

from pydantic import Field

from book_ocr.contracts.base import ArtifactContract, StrictRow
from book_ocr.contracts.identity import CreatorRole

PROPOSAL_SCHEMA_ID: Final = "book-ocr.identity-proposal"
PROPOSAL_SCHEMA_VERSION: Final = "1.0.0"
_SHA = r"^[0-9a-f]{64}$"


class ProposedValue(StrictRow):
    """One value as the page prints it, the PDF page, and the line quoted from it."""

    value: str = Field(min_length=1)
    pdf_page: int = Field(ge=1)
    quote: str = ""


class ProposedCreator(StrictRow):
    """One author, editor, or organization as the page prints the name."""

    name: str = Field(min_length=1)
    role: CreatorRole
    pdf_page: int = Field(ge=1)
    quote: str = ""


class IdentityProposal(ArtifactContract):
    """The bibliographic fields an agent read from the candidate pages, each with its page."""

    schema_id: Literal["book-ocr.identity-proposal"] = PROPOSAL_SCHEMA_ID
    schema_version: Literal["1.0.0"] = PROPOSAL_SCHEMA_VERSION
    kind: Literal["book-ocr-identity-proposal"] = "book-ocr-identity-proposal"
    reviewer: str = Field(min_length=1)
    candidate_digest: str = Field(pattern=_SHA)
    title: ProposedValue | None = None
    subtitle: ProposedValue | None = None
    creators: list[ProposedCreator] = Field(default_factory=list)
    edition: ProposedValue | None = None
    year: ProposedValue | None = None
    publisher: ProposedValue | None = None
    isbn: ProposedValue | None = None
    notes: str = ""
