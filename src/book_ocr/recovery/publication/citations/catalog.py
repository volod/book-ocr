"""Targets a reference may name, and the ones it must not.

A figure, table, or equation number is unique when one caption or display
number carries it. A page-footer echo of that same number is the running
index line, not a second item. Two captions with one number are ambiguous,
and so are several footer sightings with no caption.

A printed page links when exactly one page of the scan carries that label,
read or fitted: the rule the scan condition counts a repeat by. A fitted
folio (the structure's ``gap`` status: no numeral read, the read folios on
both sides fix it) links and says so. Two pages with one label do not link.
A page split across notes links to the note where its printed text opens,
not to one that holds only its running header and folio.
"""

import re
from collections import defaultdict
from dataclasses import dataclass, field, replace

from book_ocr.contracts.structure import (
    DocumentStructure,
    NumberedItem,
    StructureNode,
)
from book_ocr.recovery.document.structure.text import norm_printed
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar
from book_ocr.recovery.publication.vault.constants import FURNITURE_ROLES
from book_ocr.recovery.publication.vault.names import anchor_map, walk
from book_ocr.recovery.publication.vault.types import VaultFile

_ANCHOR = re.compile(r"^\^([A-Za-z][A-Za-z0-9-]*)\s*$")
_FOOTER = "page-footer"
# Folio statuses that number a page of the scan: read, or fitted between read neighbours.
_NUMBERED = frozenset({"observed", "gap"})
_FITTED = "gap"


@dataclass(frozen=True, slots=True)
class Target:
    """One block anchor in one content note. ``fitted`` marks a page whose folio was not read."""

    anchor: str
    stem: str
    fitted: bool = False


@dataclass(frozen=True, slots=True)
class ListRow:
    """One inventory item the generated list can point at."""

    number: str
    printed: str | None
    pdf_page: int
    anchor: str
    stem: str


@dataclass(frozen=True, slots=True)
class Catalog:
    """Lookups for one vault. Built after the notes exist and before they are linked."""

    unique: dict[tuple[str, str], Target]
    ambiguous: frozenset[tuple[str, str]]
    pages: dict[str, Target]
    page_ambiguous: frozenset[str]
    gaps: frozenset[str]
    rows: dict[str, tuple[ListRow, ...]]
    index_stems: frozenset[str]
    # PDF page to every note's anchor for it, the notes that print its text first. The vault
    # links the first; the projection, which knows where a cut paragraph's text falls, the first
    # it locates.
    page_targets: dict[int, tuple[Target, ...]] = field(default_factory=dict)
    # Printed label to every PDF page that carries it, read or fitted.
    page_holders: dict[str, tuple[int, ...]] = field(default_factory=dict)


def canonical(number: str) -> str:
    """``1-1`` and ``1.1`` share a key. A second item with that key is ambiguous."""
    return re.sub(r"[^a-z0-9]+", "-", number.strip().lower()).strip("-")


def build_catalog(
    files: list[VaultFile], structure: DocumentStructure, grammar: ReferenceGrammar
) -> Catalog:
    """The anchors the notes actually contain, keyed the way a citation looks them up."""
    anchors = _anchors(files)
    names = anchor_map(structure)
    unique, ambiguous, rows = _items(structure, grammar, names, anchors)
    node_unique, node_ambiguous = _nodes(structure, grammar, names, anchors)
    unique.update(node_unique)
    ambiguous = ambiguous | node_ambiguous
    page_targets = _page_targets(files, anchors)
    holders = _holders(structure)
    pages, page_ambiguous, gaps = _pages(structure, holders, page_targets)
    return Catalog(
        unique=unique,
        ambiguous=ambiguous,
        pages=pages,
        page_ambiguous=page_ambiguous,
        gaps=gaps,
        rows=rows,
        index_stems=_index_stems(files, grammar),
        page_targets=page_targets,
        page_holders=holders,
    )


def _anchors(files: list[VaultFile]) -> dict[str, str]:
    found: dict[str, str] = {}
    for file in files:
        for line in file.body.splitlines():
            matched = _ANCHOR.match(line.strip())
            if matched and matched.group(1) not in found:
                found[matched.group(1)] = file.stem
    return found


def _items(
    structure: DocumentStructure,
    grammar: ReferenceGrammar,
    names: dict[str, str],
    anchors: dict[str, str],
) -> tuple[
    dict[tuple[str, str], Target], frozenset[tuple[str, str]], dict[str, tuple[ListRow, ...]]
]:
    wanted = {kind.name for kind in grammar.kinds if kind.inventory}
    grouped: dict[tuple[str, str], list[NumberedItem]] = defaultdict(list)
    for item in structure.inventory:
        if item.kind in wanted:
            grouped[(item.kind, canonical(item.number))].append(item)
    unique: dict[tuple[str, str], Target] = {}
    ambiguous: set[tuple[str, str]] = set()
    rows: dict[str, list[ListRow]] = defaultdict(list)
    for key, items in grouped.items():
        _one_item(key, items, names, anchors, unique, ambiguous, rows)
    frozen = {kind: tuple(_ordered(found)) for kind, found in rows.items()}
    return unique, frozenset(ambiguous), frozen


def _one_item(
    key: tuple[str, str],
    items: list[NumberedItem],
    names: dict[str, str],
    anchors: dict[str, str],
    unique: dict[tuple[str, str], Target],
    ambiguous: set[tuple[str, str]],
    rows: dict[str, list[ListRow]],
) -> None:
    defining = [item for item in items if item.evidence != _FOOTER]
    pool = defining or items
    located = [row for row in (_row(item, names, anchors) for item in pool) if row is not None]
    if (len(defining) == 1 and located) or (not defining and len(items) == 1 and located):
        unique[key] = Target(located[0].anchor, located[0].stem)
    elif len(pool) > 1:
        ambiguous.add(key)
    if located and (defining or len(items) == 1):
        rows[key[0]].extend(located)


def _row(item: NumberedItem, names: dict[str, str], anchors: dict[str, str]) -> ListRow | None:
    anchor = names.get(item.block_id, "")
    stem = anchors.get(anchor, "")
    if not anchor or not stem:
        return None
    return ListRow(item.number, item.printed, item.pdf_page, anchor, stem)


def _ordered(rows: list[ListRow]) -> list[ListRow]:
    return sorted(rows, key=lambda row: (row.pdf_page, canonical(row.number), row.anchor))


def _nodes(
    structure: DocumentStructure,
    grammar: ReferenceGrammar,
    names: dict[str, str],
    anchors: dict[str, str],
) -> tuple[dict[tuple[str, str], Target], frozenset[tuple[str, str]]]:
    grouped = _group_nodes(structure, grammar)
    unique: dict[tuple[str, str], Target] = {}
    ambiguous: set[tuple[str, str]] = set()
    for key, nodes in grouped.items():
        _one_node(key, nodes, names, anchors, unique, ambiguous)
    return unique, frozenset(ambiguous)


def _group_nodes(
    structure: DocumentStructure, grammar: ReferenceGrammar
) -> dict[tuple[str, str], list[StructureNode]]:
    levels = {level: kind.name for kind in grammar.kinds for level in kind.levels}
    grouped: dict[tuple[str, str], list[StructureNode]] = defaultdict(list)
    for node in walk(structure.hierarchy):
        kind = levels.get(node.level, "")
        if kind and node.number and node.block_id:
            grouped[(kind, canonical(node.number))].append(node)
    return grouped


def _one_node(
    key: tuple[str, str],
    nodes: list[StructureNode],
    names: dict[str, str],
    anchors: dict[str, str],
    unique: dict[tuple[str, str], Target],
    ambiguous: set[tuple[str, str]],
) -> None:
    located = [
        target for target in (_node_target(node, names, anchors) for node in nodes) if target
    ]
    if len(nodes) == 1 and located:
        unique[key] = located[0]
    elif len(nodes) > 1:
        ambiguous.add(key)


def _node_target(
    node: StructureNode, names: dict[str, str], anchors: dict[str, str]
) -> Target | None:
    anchor = names.get(node.block_id or "", "")
    stem = anchors.get(anchor, "")
    if not anchor or not stem:
        return None
    return Target(anchor, stem)


def _page_targets(files: list[VaultFile], anchors: dict[str, str]) -> dict[int, tuple[Target, ...]]:
    """Each page's anchor in every note, in note order, the notes that print its text first.

    A note cut at the section cap can close on the next page's running header and folio. Its
    anchor for that page opens no text of the page; the next note's ``-note-N`` anchor does.
    """
    printing: dict[int, list[Target]] = defaultdict(list)
    other: dict[int, list[Target]] = defaultdict(list)
    for file in files:
        prints = _printed_pages(file)
        for page, anchor in file.page_anchors.items():
            if anchors.get(anchor) == file.stem:
                (printing if page in prints else other)[page].append(Target(anchor, file.stem))
    return {
        page: (*printing.get(page, ()), *other.get(page, ()))
        for page in sorted(printing.keys() | other.keys())
    }


def _printed_pages(file: VaultFile) -> set[int]:
    """The pages a note holds more of than furniture: what the projection publishes."""
    return {
        block.pdf_page
        for unit in file.units
        if unit.role not in FURNITURE_ROLES
        for block in unit.blocks
        if block.text.strip()
    }


def _holders(structure: DocumentStructure) -> dict[str, tuple[int, ...]]:
    found: dict[str, list[int]] = defaultdict(list)
    for page in structure.pages:
        if page.printed and page.status in _NUMBERED:
            found[norm_printed(page.printed)].append(page.pdf_page)
    return {label: tuple(pages) for label, pages in found.items()}


def _pages(
    structure: DocumentStructure,
    holders: dict[str, tuple[int, ...]],
    page_targets: dict[int, tuple[Target, ...]],
) -> tuple[dict[str, Target], frozenset[str], frozenset[str]]:
    """Labels one page carries, labels several carry, and fitted labels no note holds.

    The structure's ambiguous folios are numerals another page also showed. When the folio
    series settled the label on one page, that page carries it; the others' numerals were not
    their folio. Only a listed label no page carries stays ambiguous.
    """
    fitted = {page.pdf_page for page in structure.pages if page.status == _FITTED}
    unique: dict[str, Target] = {}
    ambiguous: set[str] = set()
    gaps: set[str] = set()
    for label, pages in holders.items():
        if len(pages) > 1:
            ambiguous.add(label)
            continue
        targets = page_targets.get(pages[0], ())
        if targets:
            unique[label] = replace(targets[0], fitted=pages[0] in fitted)
        elif pages[0] in fitted:
            gaps.add(label)
    ambiguous.update(
        key
        for key in (norm_printed(label) for label in structure.ambiguous_folios)
        if key not in holders
    )
    return unique, frozenset(ambiguous), frozenset(gaps)


def _index_stems(files: list[VaultFile], grammar: ReferenceGrammar) -> frozenset[str]:
    return frozenset(
        file.stem for file in files if file.node.title.casefold() in grammar.index_titles
    )
