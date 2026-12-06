"""Planted apparatus text read straight into an ontology, without a recovery run."""

import re

from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.core.contracts.evidence import NoteLocator, PageLocator
from book_ocr.knowledge.core.contracts.ontology import BookOntology
from book_ocr.knowledge.core.ontology.assemble import assemble_ontology
from book_ocr.knowledge.core.ontology.documents import DocRole, Fragment, SourceDoc
from book_ocr.knowledge.ontology.source import BookSource, PageMap
from book_ocr.recovery.publication.projection.locations import PageTarget

SHA = "a" * 64


def planted_doc(text: str, role: DocRole, doc_id: str = "book-1.md") -> SourceDoc:
    """One fragment per line, each its own block on PDF page 1."""
    fragments = [
        Fragment(
            match.start(),
            match.end(),
            False,
            page=PageLocator(kind="page", page=1, block_id=f"p0001-b{index:04d}"),
            note=NoteLocator(kind="note", file="content/x.md", anchor="p0001"),
        )
        for index, match in enumerate(re.finditer(r"[^\n]+", text))
    ]
    markers = tuple((match.start(), match.end()) for match in re.finditer(r"\{\{[^}]+\}\}", text))
    return SourceDoc(doc_id, "node", role, text, tuple(fragments), markers)


def planted_ontology(*docs: SourceDoc, pages: dict[str, int] | None = None) -> BookOntology:
    """The ontology of ``docs``; ``pages`` maps a printed page to its PDF page."""
    printed = {
        label: PageTarget(pdf, "content/x.md", f"p{pdf:04d}")
        for label, pdf in (pages or {}).items()
    }
    source = BookSource(SHA, docs, PageMap(printed))
    return assemble_ontology(source, apparatus_claims(source))
