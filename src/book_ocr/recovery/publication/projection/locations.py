"""Locate printed blocks and vault anchors in the current corpus projection."""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from book_ocr.contracts.base import JsonObject
from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.references import ReferenceTarget
from book_ocr.recovery.publication.citations.catalog import Catalog, Target
from book_ocr.recovery.publication.projection.identity import IdentifiedDocument
from book_ocr.recovery.publication.projection.write import ProjectedDocument
from book_ocr.recovery.publication.vault.constants import CONTENT_DIRNAME

# A page anchor, including the -note-N form that opens a page inside a later note.
_PAGE_ANCHOR = re.compile(r"^p(\d+)(?:-note-\d+)?$")


@dataclass(frozen=True, slots=True)
class ProjectedBlock:
    doc_id: str
    block_id: str
    char_start: int
    char_end: int


@dataclass(frozen=True, slots=True)
class ProjectionLocations:
    by_anchor: dict[tuple[str, str], ProjectedBlock]
    by_page: dict[tuple[str, int], ProjectedBlock]
    by_id: dict[str, ProjectedBlock]
    text: dict[str, str]


@dataclass(frozen=True, slots=True)
class PageTarget:
    """A printed page the vault opens: its PDF page, its anchor, and whether its folio was fitted."""

    pdf_page: int
    vault_file: str
    vault_anchor: str
    fitted: bool = False


def reference_target(block: ProjectedBlock) -> ReferenceTarget:
    return ReferenceTarget(
        doc_id=block.doc_id,
        block_id=block.block_id,
        char_start=block.char_start,
        char_end=block.char_end,
    )


def lookup_vault_target(
    target: Target | None, located: ProjectionLocations
) -> ProjectedBlock | None:
    if target is None:
        return None
    match = _PAGE_ANCHOR.match(target.anchor)
    if match is not None:
        return located.by_page.get((target.stem, int(match.group(1))))
    vault = f"{CONTENT_DIRNAME}/{target.stem}.md"
    return located.by_anchor.get((vault, target.anchor))


def page_target(
    pdf_page: int, candidates: Iterable[Target], located: ProjectionLocations, fitted: bool = False
) -> PageTarget | None:
    """The first of a page's vault anchors where the projection holds its printed text."""
    found = _first_located(candidates, located)
    if found is None:
        return None
    target, _block = found
    return PageTarget(pdf_page, f"{CONTENT_DIRNAME}/{target.stem}.md", target.anchor, fitted)


def cited_block(
    target: Target, catalog: Catalog, located: ProjectionLocations
) -> ProjectedBlock | None:
    """The block a resolved citation opens. A page falls back to the note that prints its text.

    The vault opens a page where a paragraph that reaches it starts; when the section cap cut
    that paragraph, the page's own text can sit in a later note.
    """
    match = _PAGE_ANCHOR.match(target.anchor)
    later = catalog.page_targets.get(int(match.group(1)), ()) if match else ()
    found = _first_located((target, *later), located)
    return found[1] if found else None


def _first_located(
    candidates: Iterable[Target], located: ProjectionLocations
) -> tuple[Target, ProjectedBlock] | None:
    for target in candidates:
        block = lookup_vault_target(target, located)
        if block is not None:
            return target, block
    return None


def locate_blocks(items: list[IdentifiedDocument]) -> ProjectionLocations:
    by_anchor: dict[tuple[str, str], ProjectedBlock] = {}
    by_page: dict[tuple[str, int], ProjectedBlock] = {}
    by_id: dict[str, ProjectedBlock] = {}
    text: dict[str, str] = {}
    for row in items:
        item, doc_id = row.item, row.doc_id
        text[doc_id] = item.text
        for page, raw, block in printed_blocks(item, doc_id):
            by_id.setdefault(block.block_id, block)
            anchor = raw.get("vault_anchor")
            vault = raw.get("vault_file")
            if isinstance(anchor, str) and isinstance(vault, str) and anchor:
                by_anchor.setdefault((vault, anchor), block)
            by_page.setdefault((item.stem, page), block)
    return ProjectionLocations(by_anchor, by_page, by_id, text)


def printed_blocks(
    item: ProjectedDocument, doc_id: str
) -> Iterator[tuple[int, JsonObject, ProjectedBlock]]:
    for page in item.pages:
        for raw in page.blocks:
            block = _block(doc_id, raw)
            if block is not None and _printed(item.text, block):
                yield page.page, raw, block


def _block(doc_id: str, raw: object) -> ProjectedBlock | None:
    if not isinstance(raw, dict) or raw.get("generated"):
        return None
    block_id = raw.get("block_id")
    start = raw.get("char_start")
    end = raw.get("char_end")
    if not isinstance(block_id, str) or not isinstance(start, int) or not isinstance(end, int):
        return None
    if end <= start or not block_id:
        return None
    return ProjectedBlock(doc_id, block_id, start, end)


def _printed(text: str, block: ProjectedBlock) -> bool:
    return bool(MARKER.sub("", text[block.char_start : block.char_end]).strip())
