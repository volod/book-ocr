"""Checking an agent's proposal against the candidate pages it was asked to read.

A proposal written for another candidate set is refused whole. Each value is then judged on
its own: a value that cites a page outside the set, an ISBN whose checksum fails, or a year
that is no year is refused. A value the cited page's recovered text holds is `agent` evidence.
Any other value was read from the page image alone: it is `agent-image` and waits for the
operator. The creators are judged as one list, since a citation takes them together.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from book_ocr.contracts.identity import (
    FIELD_NAMES,
    Bibliographic,
    Creator,
    Evidence,
    FieldName,
    FieldValue,
    Provenance,
)
from book_ocr.contracts.identity_proposal import IdentityProposal, ProposedValue
from book_ocr.recovery.identity.assist.candidates import CandidateSet
from book_ocr.recovery.identity.constants import IDENTITY_DIRNAME, PROPOSAL_FILENAME
from book_ocr.recovery.identity.fields.isbn import isbns_in
from book_ocr.recovery.identity.fields.model import SCALAR_FIELDS, holds, normalized_value
from book_ocr.recovery.identity.fields.names import split_name
from book_ocr.recovery.identity.fields.pages import FieldPage

ReadFrom = Literal["text", "image", "refused"]
UNREADABLE = {
    "isbn": "the ISBN checksum fails: a misread or mistyped digit",
    "year": "not a four-digit year in the plausible range",
}


@dataclass(frozen=True, slots=True)
class Judged:
    """One proposed field: what was proposed, where it was read, and the value it would be."""

    field: FieldName
    proposed: str
    pdf_page: int
    read_from: ReadFrom
    reason: str
    value: FieldValue | None = None
    creators: tuple[Creator, ...] = ()

    def normalized(self) -> str:
        if self.creators:
            return _creator_key(self.creators)
        return self.value.normalized if self.value is not None else self.proposed


def proposal_path(run_dir: Path) -> Path:
    return run_dir / IDENTITY_DIRNAME / PROPOSAL_FILENAME


def read_proposal(path: Path) -> IdentityProposal:
    return IdentityProposal.model_validate_json(path.read_text(encoding="utf-8"))


def require_current(proposal: IdentityProposal, candidates: CandidateSet) -> None:
    """Refuse a proposal that answered another candidate set, scan, or recovered text."""
    if proposal.candidate_digest != candidates.digest:
        raise ValueError(
            "refusing the proposal: it answered another candidate set (another scan, or pages "
            "whose recovered text has changed since); run book-ocr identify --assist again"
        )


def judge(proposal: IdentityProposal, candidates: CandidateSet) -> list[Judged]:
    """Every proposed field, in record order, judged against the candidate pages."""
    found: list[Judged] = []
    for name in SCALAR_FIELDS:
        item = getattr(proposal, name)
        if isinstance(item, ProposedValue):
            found.append(_scalar(name, item, candidates, proposal.reviewer))
    if proposal.creators:
        found.append(_creators(proposal, candidates))
    return sorted(found, key=lambda judged: FIELD_NAMES.index(judged.field))


def current_value(bib: Bibliographic, name: FieldName) -> str | None:
    """The normalized value a field holds now, comparable with `Judged.normalized`."""
    if name == "creators":
        return _creator_key(bib.creators) or None
    if name == "isbn":
        return bib.primary_isbn
    value: FieldValue | None = getattr(bib, name)
    return value.normalized if value is not None else None


def _creator_key(creators: Sequence[Creator]) -> str:
    """The creators compared as one value: names and roles, in order."""
    return "; ".join(f"{creator.name} ({creator.role})" for creator in creators)


def _scalar(name: str, item: ProposedValue, candidates: CandidateSet, reviewer: str) -> Judged:
    field_name: FieldName = name  # type: ignore[assignment]
    text = " ".join(item.value.split())
    refused = _outside(item.pdf_page, candidates)
    normalized = normalized_value(name, text)
    if refused is None and normalized is None:
        refused = UNREADABLE.get(name, "nothing readable in the value")
    if refused is not None or normalized is None:
        return Judged(field_name, text, item.pdf_page, "refused", refused or "")
    page = candidates.text_page(item.pdf_page)
    on_text = page is not None and _shows(name, text, normalized, page)
    provenance: Provenance = "agent" if on_text else "agent-image"
    value = FieldValue(
        value=text,
        normalized=normalized,
        provenance=provenance,
        evidence=[_evidence(page, item.pdf_page, text, item.quote)],
        note=_note(reviewer, on_text),
    )
    return Judged(field_name, text, item.pdf_page, "text" if on_text else "image", "", value)


def _creators(proposal: IdentityProposal, candidates: CandidateSet) -> Judged:
    names = "; ".join(" ".join(c.name.split()) for c in proposal.creators)
    first = proposal.creators[0].pdf_page
    found: list[Creator] = []
    for item in proposal.creators:
        refused = _outside(item.pdf_page, candidates)
        if refused is not None:
            return Judged("creators", names, item.pdf_page, "refused", f"{item.name}: {refused}")
        name = " ".join(item.name.split())
        page = candidates.text_page(item.pdf_page)
        on_text = page is not None and holds(page, name)
        family, given = (name, "") if item.role == "organization" else split_name(name)
        found.append(
            Creator(
                name=name,
                family=family,
                given=given,
                role=item.role,
                provenance="agent" if on_text else "agent-image",
                evidence=[_evidence(page, item.pdf_page, name, item.quote)],
            )
        )
    image = any(creator.provenance == "agent-image" for creator in found)
    return Judged("creators", names, first, "image" if image else "text", "", None, tuple(found))


def _outside(pdf_page: int, candidates: CandidateSet) -> str | None:
    if pdf_page in candidates.numbers():
        return None
    return f"PDF page {pdf_page} is not one of the candidate pages"


def _shows(name: str, text: str, normalized: str, page: FieldPage) -> bool:
    if name == "isbn":
        return normalized in isbns_in(page.text)
    return holds(page, text)


def _evidence(page: FieldPage | None, pdf_page: int, value: str, quote: str) -> Evidence:
    quoted = " ".join(quote.split()) or value
    if page is None:
        return Evidence(pdf_page=pdf_page, quote=quoted)
    return page.evidence(value).model_copy(update={"quote": quoted})


def _note(reviewer: str, on_text: bool) -> str:
    if on_text:
        return f"proposed by {reviewer}; the recovered text confirms it"
    return f"read from the page image by {reviewer}; the recovered text does not show it"
