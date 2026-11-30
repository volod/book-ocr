"""The evidence boundary of the ontology: the projected corpus documents of one run.

The ontology reads the same text the corpus publishes, so every evidence offset is an offset a
consumer can open. An unresolved reading is a marker token in that text and never evidence. A
block's own marker (low confidence, orphaned edit) taints the whole block; an unresolved span
taints only the characters its token covers.
"""

from dataclasses import dataclass
from typing import Literal

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.ontology import EvidenceRole, EvidenceSpan
from book_ocr.contracts.structure import DocumentStructure
from book_ocr.project.build import identified, project_documents
from book_ocr.project.locations import locate_blocks
from book_ocr.project.references import observed_pages
from book_ocr.project.write import ProjectedDocument
from book_ocr.render.catalog import build_catalog
from book_ocr.render.grammar import ReferenceGrammar
from book_ocr.render.names import walk
from book_ocr.render.segment import prepare
from book_ocr.render.types import BookLoad

DocRole = Literal["glossary", "index", "body"]

GLOSSARY_TITLES = frozenset({"glossary", "glossary of terms", "terminology", "definitions"})
# A marker on a block, not on a span inside it: the whole block is uncertain.
_BLOCK_REASONS = frozenset({"low-confidence", "orphaned", "empty", "omission", "page-failed"})


@dataclass(frozen=True, slots=True)
class Fragment:
    """One printed block's characters in a projected document."""

    block_id: str
    pdf_page: int
    char_start: int
    char_end: int
    vault_file: str
    vault_anchor: str
    tainted: bool


@dataclass(frozen=True, slots=True)
class SourceDoc:
    """One projected document, the role its section plays, and where each block sits."""

    doc_id: str
    node_id: str
    role: DocRole
    text: str
    fragments: tuple[Fragment, ...]
    markers: tuple[tuple[int, int], ...]

    def tainted(self, start: int, end: int) -> bool:
        """True when an unresolved token or a block marker touches ``[start, end)``."""
        if any(left < end and start < right for left, right in self.markers):
            return True
        return any(
            item.tainted and item.char_start < end and start < item.char_end
            for item in self.fragments
        )

    def evidence(self, start: int, end: int, role: EvidenceRole, method: str) -> list[EvidenceSpan]:
        """One evidence row per block the span covers, clipped to that block."""
        rows: list[EvidenceSpan] = []
        for item in self.fragments:
            left, right = max(start, item.char_start), min(end, item.char_end)
            if right <= left or not self.text[left:right].strip():
                continue
            rows.append(
                EvidenceSpan(
                    role=role,
                    method=method,
                    doc_id=self.doc_id,
                    char_start=left,
                    char_end=right,
                    pdf_page=item.pdf_page,
                    block_id=item.block_id,
                    vault_file=item.vault_file,
                    vault_anchor=item.vault_anchor,
                )
            )
        return rows


@dataclass(frozen=True, slots=True)
class BookSource:
    """Every projected document of one run, and the printed page each folio maps to."""

    source_sha256: str
    docs: tuple[SourceDoc, ...]
    printed_pages: dict[str, int]


def book_source(
    loaded: BookLoad, section_cap: int, slug: str, grammar: ReferenceGrammar
) -> BookSource:
    """The corpus documents of ``loaded`` as the projection would write them."""
    blocks = prepare(loaded.blocks, loaded.structure)
    documents, files = project_documents(loaded, blocks, section_cap, slug, grammar)
    catalog = build_catalog(files, loaded.structure, grammar)
    prepared = identified(documents)
    located = locate_blocks(prepared)
    titles = _titles(loaded.structure)
    docs = tuple(
        _doc(item, doc_id, _role(titles.get(item.node_id, ""), item.stem, catalog.index_stems))
        for item, doc_id in prepared
    )
    pages = observed_pages(loaded.structure, catalog, located)
    return BookSource(loaded.config.source.sha256, docs, pages)


def _titles(structure: DocumentStructure) -> dict[str, str]:
    return {node.node_id: node.title for node in walk(structure.hierarchy)}


def _role(title: str, stem: str, index_stems: frozenset[str]) -> DocRole:
    if stem in index_stems:
        return "index"
    if " ".join(title.casefold().split()) in GLOSSARY_TITLES:
        return "glossary"
    return "body"


def _doc(item: ProjectedDocument, doc_id: str, role: DocRole) -> SourceDoc:
    fragments: list[Fragment] = []
    for page in item.pages:
        for raw in page.blocks:
            fragment = _fragment(page.page, raw)
            if fragment is not None:
                fragments.append(fragment)
    fragments.sort(key=lambda row: (row.char_start, row.char_end))
    markers = tuple(
        (match.start(), match.end())
        for match in MARKER.finditer(item.text)
        if match.group(1) not in _BLOCK_REASONS
    )
    return SourceDoc(doc_id, item.node_id, role, item.text, tuple(fragments), markers)


def _fragment(pdf_page: int, raw: object) -> Fragment | None:
    if not isinstance(raw, dict) or raw.get("generated"):
        return None
    block_id, start, end = raw.get("block_id"), raw.get("char_start"), raw.get("char_end")
    vault, anchor = raw.get("vault_file"), raw.get("vault_anchor")
    if not isinstance(block_id, str) or not block_id:
        return None
    if not isinstance(start, int) or not isinstance(end, int) or end <= start:
        return None
    if not isinstance(vault, str) or not isinstance(anchor, str) or not vault or not anchor:
        return None
    markers = raw.get("markers")
    tainted = isinstance(markers, list) and any(
        isinstance(row, dict) and row.get("reason") in _BLOCK_REASONS for row in markers
    )
    return Fragment(block_id, pdf_page, start, end, vault, anchor, tainted)
