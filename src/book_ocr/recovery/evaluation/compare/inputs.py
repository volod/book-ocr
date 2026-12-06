"""Reference accepts, the digest a commit can hold, and the comparison manifest.

Recovered page text stays out of git. The comparison refuses to choose a pipeline
unless every reference page carries an accept.
"""

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationError

from book_ocr.contracts.base import StrictRow
from book_ocr.contracts.pilot_review import PILOT_REFERENCE_ACCEPTANCE, PilotReferenceAcceptance
from book_ocr.recovery.evaluation.metrics.reference.transcription import RefPage


class PageAccept(StrictRow):
    """One reviewer accept. A false accept does not validate."""

    pdf_page: int = Field(ge=1)
    reviewer: str = Field(min_length=1)
    accepted: Literal[True]


class AcceptRecord(StrictRow):
    """The accepts file beside a reference transcription.

    Read from the finalized pilot acceptance record, it also carries the digest of the exact
    reference pages that were accepted, so the comparison scores those bytes and no others.
    """

    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    pages: list[PageAccept] = Field(min_length=1)
    reference_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


def reference_digest(pages: Sequence[RefPage]) -> str:
    """SHA-256 of the pages in PDF order. The same pages digest the same way."""
    ordered = sorted(pages, key=lambda page: page.pdf_page)
    payload = json.dumps(
        [page.model_dump(mode="json") for page in ordered],
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def load_accepts(path: Path) -> AcceptRecord:
    """Read the finalized ``acceptance.json`` or an ``accepts.json``. Anything else is refused."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and payload.get("schema_id") == PILOT_REFERENCE_ACCEPTANCE:
            return _from_acceptance(PilotReferenceAcceptance.model_validate(payload))
        return AcceptRecord.model_validate(payload)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
        raise ValueError(
            f"the comparison cannot start: {path} is not an accepts record: {exc}"
        ) from exc


def _from_acceptance(record: PilotReferenceAcceptance) -> AcceptRecord:
    """Every page the finalized record names is accepted by its named reviewer."""
    return AcceptRecord(
        source_sha256=record.source_sha256,
        pages=[
            PageAccept(pdf_page=row.pdf_page, reviewer=row.reviewer, accepted=True)
            for row in record.pages
        ],
        reference_sha256=record.reference_sha256,
    )


def require_accepts(
    pages: list[RefPage], record: AcceptRecord, source_sha256: str | None = None
) -> None:
    """Every reference page is accepted, and the checksum matches when one is given."""
    if source_sha256 is not None and record.source_sha256 != source_sha256:
        raise ValueError("accepts source checksum does not match the scan")
    accepted = {row.pdf_page for row in record.pages}
    missing = [page.pdf_page for page in pages if page.pdf_page not in accepted]
    if missing:
        listed = ", ".join(str(page) for page in missing)
        raise ValueError(f"the comparison cannot start: unaccepted pilot pages: {listed}")
