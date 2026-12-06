"""The evidence boundary of the ontology: the projected corpus documents of one run.

The ontology reads the same text the corpus publishes, so every evidence offset is an offset a
consumer can open. An unresolved reading is a marker token in that text and never evidence. A
block's own marker (low confidence, orphaned edit) taints the whole block; an unresolved span
taints only the characters its token covers.
"""

from bisect import bisect_right
from dataclasses import dataclass, field
from operator import attrgetter
from typing import Literal

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.ontology import EvidenceRole, EvidenceSpan
from book_ocr.contracts.structure import StructureNode
from book_ocr.recovery.document.structure.term_lists import TermListRole, term_list_role
from book_ocr.recovery.publication.citations.catalog import Catalog, build_catalog
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar
from book_ocr.recovery.publication.projection.build import identified, project_documents
from book_ocr.recovery.publication.projection.locations import (
    PageTarget,
    ProjectionLocations,
    locate_blocks,
)
from book_ocr.recovery.publication.projection.references import (
    pdf_page_targets,
    printed_page_targets,
)
from book_ocr.recovery.publication.projection.write import ProjectedDocument
from book_ocr.recovery.publication.vault.notes.segment import prepare
from book_ocr.recovery.publication.vault.types import BookLoad

DocRole = Literal["glossary", "index", "body"] | TermListRole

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

    def cite(
        self, doc_id: str, start: int, end: int, role: EvidenceRole, method: str
    ) -> EvidenceSpan:
        return EvidenceSpan(
            role=role,
            method=method,
            doc_id=doc_id,
            char_start=start,
            char_end=end,
            pdf_page=self.pdf_page,
            block_id=self.block_id,
            vault_file=self.vault_file,
            vault_anchor=self.vault_anchor,
        )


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
        first = bisect_right(self.fragments, start, key=attrgetter("char_end"))
        for index in range(first, len(self.fragments)):
            item = self.fragments[index]
            if item.char_start >= end:
                break
            left, right = max(start, item.char_start), min(end, item.char_end)
            if right <= left or not self.text[left:right].strip():
                continue
            rows.append(item.cite(self.doc_id, left, right, role, method))
        return rows

    def resolved(self, start: int, end: int, role: EvidenceRole, method: str) -> list[EvidenceSpan]:
        """Cite the entire span or refuse markers, tainted blocks, and generated text."""
        if not 0 <= start < end <= len(self.text) or MARKER.search(self.text, start, end):
            return []
        # A partial marker matched by an extractor also counts as unresolved.
        marker = bisect_right(self.markers, (start, end))
        if marker and self.markers[marker - 1][1] > start:
            return []
        if marker < len(self.markers) and self.markers[marker][0] < end:
            return []
        rows = self.evidence(start, end, role, method)
        cursor = start
        for row in rows:
            block = self.fragments[
                bisect_right(self.fragments, row.char_start, key=attrgetter("char_end"))
            ]
            if block.tainted or self.text[cursor : row.char_start].strip():
                return []
            cursor = row.char_end
        return rows if not self.text[cursor:end].strip() else []

    def borders_marker(self, start: int, end: int) -> bool:
        """An adjacent marker can stand for another character of the same term."""
        before = bisect_right(self.markers, (start, start))
        after = bisect_right(self.markers, (end, end))
        return (before > 0 and self.markers[before - 1][1] == start) or (
            after < len(self.markers) and self.markers[after][0] == end
        )


@dataclass(frozen=True, slots=True)
class PageMap:
    """Where a printed page opens in the vault, and the pages of the scan that carry each label.

    ``printed`` holds a label exactly one page of the scan carries; ``holders`` holds every
    label the structure numbered, so a label the scan lacks or repeats can be worded as such.
    """

    printed: dict[str, PageTarget] = field(default_factory=dict)
    by_pdf: dict[int, PageTarget] = field(default_factory=dict)
    holders: dict[str, tuple[int, ...]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class BookSource:
    """Every projected document of one run, and the printed page each folio maps to."""

    source_sha256: str
    docs: tuple[SourceDoc, ...]
    pages: PageMap = field(default_factory=PageMap)


@dataclass(frozen=True, slots=True)
class SourceProjection:
    source: BookSource
    documents: list[tuple[ProjectedDocument, str]]
    catalog: Catalog
    locations: ProjectionLocations
    nodes_by_stem: dict[str, StructureNode]


def book_source(
    loaded: BookLoad, section_cap: int, slug: str, grammar: ReferenceGrammar
) -> BookSource:
    """The corpus documents of ``loaded`` as the projection would write them."""
    return source_projection(loaded, section_cap, slug, grammar).source


def source_projection(
    loaded: BookLoad, section_cap: int, slug: str, grammar: ReferenceGrammar
) -> SourceProjection:
    """Build the shared source view and keep the lookups for printed cross-references."""
    blocks = prepare(loaded.blocks, loaded.structure)
    documents, files = project_documents(loaded, blocks, section_cap, slug, grammar)
    catalog = build_catalog(files, loaded.structure, grammar)
    prepared = identified(documents)
    located = locate_blocks(prepared)
    nodes_by_stem = {file.stem: file.node for file in files}
    docs = tuple(
        _doc(item, doc_id, _role(nodes_by_stem[item.stem].title, item.stem, catalog.index_stems))
        for item, doc_id in prepared
    )
    pages = PageMap(
        printed_page_targets(loaded.structure, catalog, located),
        pdf_page_targets(catalog, located),
        catalog.page_holders,
    )
    source = BookSource(loaded.config.source.sha256, docs, pages)
    return SourceProjection(source, prepared, catalog, located, nodes_by_stem)


def _role(title: str, stem: str, index_stems: frozenset[str]) -> DocRole:
    if stem in index_stems:
        return "index"
    label = " ".join(title.casefold().split())
    if label in GLOSSARY_TITLES:
        return "glossary"
    return term_list_role(title) or "body"


def _doc(item: ProjectedDocument, doc_id: str, role: DocRole) -> SourceDoc:
    fragments: list[Fragment] = []
    for page in item.pages:
        for raw in page.blocks:
            fragment = _fragment(page.page, raw)
            if fragment is not None:
                fragments.append(fragment)
    fragments.sort(key=lambda row: (row.char_start, row.char_end))
    markers = tuple((match.start(), match.end()) for match in MARKER.finditer(item.text))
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
