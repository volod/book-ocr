"""Read one section span through the flow builder and return the units the vault writes.

The vault and the corpus both pack these units, so a passage reads as one
paragraph in both, and a cited table or figure follows its citing passage in
both. Each unit keeps the blocks it was made of, so every fragment keeps its
page and its region.
"""

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from book_ocr.contracts.structure import DocumentStructure
from book_ocr.recovery.document.flow.build import build_flow
from book_ocr.recovery.document.flow.types import Cites, FlowBlock, FlowItem, FlowRules, NumberKey
from book_ocr.recovery.pipeline.cache import page_dir
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.preprocess.variants.records import read_signals, signals_path
from book_ocr.recovery.publication.citations.catalog import canonical
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar
from book_ocr.recovery.publication.vault.text.prose import join_lines, passage
from book_ocr.recovery.publication.vault.types import FlowEntry, RenderBlock, Unit

Href = Callable[[int], str]
_FOOTER = "page-footer"


def turned_pages(run_dir: Path, pages: Sequence[int], page_count: int) -> frozenset[int]:
    """Pages whose recorded orientation is not upright: their boxes are not in reading frame."""
    turned: set[int] = set()
    for pdf_page in pages:
        path = signals_path(page_dir(run_dir, page_id(pdf_page, page_count)))
        if path.is_file() and read_signals(path).orientation_deg != 0:
            turned.add(pdf_page)
    return frozenset(turned)


def flow_numbers(structure: DocumentStructure) -> dict[str, NumberKey]:
    """Block id to the figure, table, or equation number it prints. A footer echo is not one."""
    return {
        item.block_id: (item.kind, canonical(item.number))
        for item in structure.inventory
        if item.evidence != _FOOTER
    }


def citation_reader(grammar: ReferenceGrammar) -> Cites:
    """Every figure, table, and equation number a passage cites under ``grammar``."""
    kinds = [kind for kind in grammar.kinds if kind.inventory]

    def cites(text: str) -> frozenset[NumberKey]:
        found: set[NumberKey] = set()
        for kind in kinds:
            for match in kind.phrase.finditer(text):
                for number in kind.number.finditer(match.group(0)):
                    found.add((kind.name, canonical(number.group(1))))
        return frozenset(found)

    return cites


def caption_number(text: str, grammar: ReferenceGrammar) -> NumberKey | None:
    """The figure, table, or equation number a caption opens with, when it opens with one."""
    opening = text.lstrip()
    for kind in grammar.kinds:
        if not kind.inventory:
            continue
        match = kind.phrase.match(opening)
        number = kind.number.search(match.group(0)) if match is not None else None
        if number is not None:
            return (kind.name, canonical(number.group(1)))
    return None


def flow_units(
    blocks: list[RenderBlock],
    href: Href,
    rules: FlowRules | None = None,
    numbers: Mapping[str, NumberKey] | None = None,
) -> tuple[list[Unit], list[FlowEntry]]:
    """The span's units in flow order, and one entry per flow item."""
    known = numbers or {}
    items = build_flow([_flow_block(block, known) for block in blocks], rules)
    units: list[Unit] = []
    entries: list[FlowEntry] = []
    for item in items:
        units.extend(_units(item, blocks, href))
        entries.append(_entry(item, blocks))
    return units, entries


def _flow_block(block: RenderBlock, numbers: Mapping[str, NumberKey]) -> FlowBlock:
    region = block.region
    box = None if region is None else (region.x0, region.y0, region.x1, region.y1)
    return FlowBlock(
        key=block.block_id or block.page_id,
        pdf_page=block.pdf_page,
        role=block.role,
        text=block.text,
        box=box,
        page_width=float(region.width) if region is not None else 1.0,
        paragraph=block.paragraph,
        number=_number(block, numbers),
    )


def _number(block: RenderBlock, numbers: Mapping[str, NumberKey]) -> NumberKey | None:
    found = numbers.get(block.block_id)
    if found is not None:
        return found
    if block.formula is not None and block.formula.equation_number:
        return ("equation", canonical(block.formula.equation_number))
    return None


def _units(item: FlowItem, blocks: list[RenderBlock], href: Href) -> list[Unit]:
    if item.kind in ("figure", "table") and len(item.members) > 1:
        members = tuple(blocks[index] for index in item.members)
        text = "\n\n".join(piece for piece in (passage(b, href) for b in members) if piece)
        return [Unit("pair", members, text, False, flow=item.kind)]
    if item.kind == "passage":
        return [_unit(tuple(blocks[index] for index in item.members), href, item.kind)]
    return [_unit(tuple(blocks[index] for index in run), href, item.kind) for run in item.runs]


def _unit(members: tuple[RenderBlock, ...], href: Href, kind: str) -> Unit:
    if members[0].role == "body":
        return Unit(
            "paragraph",
            members,
            join_lines(members, href),
            splittable=not any(block.marks for block in members),
            flow=kind,
        )
    return Unit(members[0].role, members, passage(members[0], href), False, flow=kind)


def _entry(item: FlowItem, blocks: list[RenderBlock]) -> FlowEntry:
    return FlowEntry(
        kind=item.kind,
        blocks=tuple(blocks[index] for index in item.members),
        joins=item.joins,
        moved=item.moved,
        flags=item.flags,
    )
