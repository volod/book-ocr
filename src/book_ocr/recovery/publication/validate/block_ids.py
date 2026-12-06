"""Block ids that Obsidian would not file where the renderer meant them.

Obsidian files a ``^name`` line under the Markdown section directly above it and keeps
one id per section (`book_ocr.recovery.publication.vault.block_ids`). So an id line right after
another id line replaces it, an id line with no section above it has nothing to name, and a page
anchor that is not on its own carrier names the previous page's last block.
"""

import re

from book_ocr.recovery.publication.validate.constants import UNINDEXED_ANCHOR
from book_ocr.recovery.publication.validate.text import anchor_line_name, plain_lines
from book_ocr.recovery.publication.validate.types import Finding, VaultDoc
from book_ocr.recovery.publication.vault.block_ids import ANCHOR_CARRIER

# A page anchor, including the -note-N form that opens a page inside a later note.
_PAGE = re.compile(r"^p\d+(-note-\d+)?$")


def block_id_findings(docs: list[VaultDoc]) -> list[Finding]:
    """Every id in the notes that the app would lose or file on the wrong block."""
    findings: list[Finding] = []
    for doc in docs:
        findings.extend(_note_findings(doc))
    return findings


def _note_findings(doc: VaultDoc) -> list[Finding]:
    findings: list[Finding] = []
    above: str | None = None
    for line in plain_lines(doc.body):
        stripped = line.strip()
        if not stripped:
            continue
        name = anchor_line_name(stripped)
        if name is not None:
            findings.extend(Finding(UNINDEXED_ANCHOR, doc.rel, p) for p in _problems(name, above))
        above = stripped
    return findings


def _problems(name: str, above: str | None) -> list[str]:
    if above is None:
        return [f"block anchor ^{name} has no block above it"]
    problems: list[str] = []
    previous = anchor_line_name(above)
    if previous is not None:
        problems.append(f"block anchor ^{previous} is replaced by ^{name} on the same block")
    if _PAGE.match(name) and above != ANCHOR_CARRIER:
        problems.append(f"page anchor ^{name} names the block before its page, not a carrier")
    return problems
