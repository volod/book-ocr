"""Check the citation and page-bearing extended names on the reading notes."""

from book_ocr.contracts.identity import DocumentIdentity
from book_ocr.recovery.publication.validate.constants import CITATION_MISMATCH
from book_ocr.recovery.publication.validate.types import BookContext, Finding, VaultDoc
from book_ocr.recovery.publication.vault.constants import LIST_FILENAMES, TOC_FILENAME
from book_ocr.recovery.publication.vault.notes.page_index import PAGE_INDEX_FILENAME
from book_ocr.recovery.publication.vault.notes.properties import (
    CITATION_PROPERTY,
    EXTENDED_NAME_PROPERTY,
    read_yaml_text,
)

_READING_NAVIGATION = {TOC_FILENAME, PAGE_INDEX_FILENAME, *(name for _, name, _ in LIST_FILENAMES)}


def citation_findings(ctx: BookContext) -> list[Finding]:
    """A finding for each note whose citation or extended name disagrees with the record."""
    reading = [*ctx.content, *(doc for doc in ctx.docs if doc.rel in _READING_NAVIGATION)]
    return [finding for doc in reading for finding in _note(doc, ctx.identity)]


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
