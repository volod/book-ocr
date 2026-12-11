"""Every note names the book by the run's identity record, and by nothing else.

The contents note and every content note carry the result's citation and their extended name in
their properties. A note whose citation differs from the record, or that carries none while the
run has one, was rendered from other evidence: the vault is rendered again, never edited.
"""

from book_ocr.contracts.identity import DocumentIdentity
from book_ocr.recovery.publication.validate.constants import CITATION_MISMATCH
from book_ocr.recovery.publication.validate.types import BookContext, Finding, VaultDoc
from book_ocr.recovery.publication.vault.notes.properties import (
    CITATION_PROPERTY,
    EXTENDED_NAME_PROPERTY,
    read_yaml_text,
)

_METADATA_PREFIX = "metadata/"


def citation_findings(ctx: BookContext) -> list[Finding]:
    """A finding for each note whose citation or extended name disagrees with the record."""
    required = {doc.rel for doc in ctx.content}
    if ctx.toc is not None:
        required.add(ctx.toc.rel)
    findings: list[Finding] = []
    for doc in ctx.docs:
        if doc.rel.startswith(_METADATA_PREFIX):
            continue
        if doc.rel in required or CITATION_PROPERTY in doc.matter:
            findings.extend(_note(doc, ctx.identity))
    return findings


def _note(doc: VaultDoc, identity: DocumentIdentity | None) -> list[Finding]:
    raw = doc.matter.get(CITATION_PROPERTY)
    if identity is None:
        if raw is None:
            return []
        return [_finding(doc, "the note names a citation but the run has no identity record")]
    if raw is None:
        return [_finding(doc, "the note carries no citation; render the vault again")]
    cited = read_yaml_text(raw)
    if cited != identity.citation:
        return [_finding(doc, "the note's citation differs from the identity record")]
    named = read_yaml_text(doc.matter.get(EXTENDED_NAME_PROPERTY, ""))
    if named is None or f" In: {identity.citation} " not in named:
        return [_finding(doc, "the note's extended name does not hold the citation")]
    return []


def _finding(doc: VaultDoc, detail: str) -> Finding:
    return Finding(CITATION_MISMATCH, doc.rel, detail)
