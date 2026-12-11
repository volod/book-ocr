"""What the identity record says about a stored agent proposal that is not in the citation.

Every proposed value the citation does not carry becomes a rejected candidate with its reason:
refused, read from the image and waiting for the operator, not yet folded in, or differing from
the value the field holds. A stale or unreadable proposal is left out with a log line.
"""

import logging
from pathlib import Path

from book_ocr.contracts.identity import Bibliographic, Evidence, RejectedCandidate
from book_ocr.recovery.identity.assist.candidates import candidate_set
from book_ocr.recovery.identity.assist.judge import (
    Judged,
    current_value,
    judge,
    proposal_path,
    read_proposal,
)
from book_ocr.recovery.publication.vault.types import BookLoad
from book_ocr.support.fsutil import sha256_file

PROPOSAL_INPUT = "proposal_sha256"
logger = logging.getLogger(__name__)


def proposal_findings(
    run_dir: Path, loaded: BookLoad, bib: Bibliographic
) -> tuple[list[RejectedCandidate], dict[str, str]]:
    """The proposal's values the fields do not carry, and the proposal's digest as an input."""
    path = proposal_path(run_dir)
    if not path.is_file():
        return [], {}
    try:
        proposal = read_proposal(path)
    except ValueError as exc:
        logger.warning("ignoring %s: it is not an identity proposal (%s)", path, exc)
        return [], {}
    candidates = candidate_set(run_dir, loaded)
    if proposal.candidate_digest != candidates.digest:
        logger.info("ignoring %s: it answered another candidate set", path)
        return [], {}
    found = [
        _rejected(item, bib, proposal.reviewer)
        for item in judge(proposal, candidates)
        if item.read_from == "refused" or item.normalized() != current_value(bib, item.field)
    ]
    return found, {PROPOSAL_INPUT: sha256_file(path)}


def _rejected(item: Judged, bib: Bibliographic, reviewer: str) -> RejectedCandidate:
    if item.read_from == "refused":
        reason = f"proposed by {reviewer}; refused: {item.reason}"
    elif item.read_from == "image":
        reason = f"read from the page image by {reviewer}; enters when the operator accepts it"
    elif current_value(bib, item.field) is None:
        reason = f"proposed by {reviewer}; enters when the operator folds the proposal in"
    else:
        reason = f"proposed by {reviewer}; the field holds another value"
    return RejectedCandidate(
        field=item.field,
        value=item.proposed,
        reason=reason,
        evidence=[Evidence(pdf_page=item.pdf_page, quote=item.proposed)],
    )
