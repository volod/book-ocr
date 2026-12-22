"""The book's evidence source: the projected corpus documents of one run.

The ontology reads the same text the corpus publishes, so every evidence offset is an offset a
consumer can open. An unresolved reading is a marker token in that text and never evidence. A
block's own marker (low confidence, orphaned edit) taints the whole block; an unresolved span
taints only the characters its token covers. `BookSource` implements the core's
evidence source protocol in `kn_ontology.port` over these documents.
"""

from dataclasses import dataclass, field

from kn_ontology.contracts.evidence import NoteLocator, PageLocator
from kn_ontology.ontology.documents import DocRole, Fragment, SourceDoc

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.structure import StructureNode
from book_ocr.recovery.document.structure.term_lists import term_list_role
from book_ocr.recovery.publication.citations.catalog import Catalog, build_catalog
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar
from book_ocr.recovery.publication.projection.build import project_documents
from book_ocr.recovery.publication.projection.identity import (
    IdentifiedDocument,
    identified,
    segmentation_of,
)
from book_ocr.recovery.publication.projection.language import detect_language
from book_ocr.recovery.publication.projection.locations import (
    PageTarget,
    ProjectionLocations,
    locate_blocks,
)
from book_ocr.recovery.publication.projection.references import (
    pdf_page_targets,
    printed_page_targets,
)
from book_ocr.recovery.publication.vault.notes.segment import prepare
from book_ocr.recovery.publication.vault.types import BookLoad

GLOSSARY_TITLES = frozenset({"glossary", "glossary of terms", "terminology", "definitions"})
# A marker on a block, not on a span inside it: the whole block is uncertain.
_BLOCK_REASONS = frozenset({"low-confidence", "orphaned", "empty", "omission", "page-failed"})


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

    def language(self) -> str:
        """A script-based guess over every document's text."""
        return detect_language("\n".join(doc.text for doc in self.docs))


@dataclass(frozen=True, slots=True)
class SourceProjection:
    source: BookSource
    documents: list[IdentifiedDocument]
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
    digest = loaded.config.source.sha256
    prepared = identified(documents, segmentation_of(digest, files))
    located = locate_blocks(prepared)
    nodes_by_stem = {file.stem: file.node for file in files}
    docs = tuple(
        _doc(row, _role(nodes_by_stem[row.item.stem].title, row.item.stem, catalog.index_stems))
        for row in prepared
    )
    pages = PageMap(
        printed_page_targets(loaded.structure, catalog, located),
        pdf_page_targets(catalog, located),
        catalog.page_holders,
    )
    source = BookSource(digest, docs, pages)
    return SourceProjection(source, prepared, catalog, located, nodes_by_stem)


def _role(title: str, stem: str, index_stems: frozenset[str]) -> DocRole:
    if stem in index_stems:
        return "index"
    label = " ".join(title.casefold().split())
    if label in GLOSSARY_TITLES:
        return "glossary"
    return term_list_role(title) or "body"


def _doc(row: IdentifiedDocument, role: DocRole) -> SourceDoc:
    item = row.item
    fragments: list[Fragment] = []
    for page in item.pages:
        for raw in page.blocks:
            fragment = _fragment(page.page, raw)
            if fragment is not None:
                fragments.append(fragment)
    fragments.sort(key=lambda row: (row.char_start, row.char_end))
    text = item.recovered
    markers = tuple((match.start(), match.end()) for match in MARKER.finditer(text))
    return SourceDoc(row.doc_id, item.node_id, role, text, tuple(fragments), markers)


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
    return Fragment(
        start,
        end,
        tainted,
        page=PageLocator(kind="page", page=pdf_page, block_id=block_id),
        note=NoteLocator(kind="note", file=vault, anchor=anchor),
    )
