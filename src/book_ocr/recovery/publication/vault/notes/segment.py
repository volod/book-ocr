"""Turn reading order into section files, splitting only where a boundary allows.

Each span is read through the flow builder first. A formula, a table, and a
figure with its caption stay whole. A paragraph is split only when that
paragraph alone is longer than the cap, and a part never ends on a passage that
the next part finishes: that passage moves into the next part. Which node owns
each block is decided in `ownership`.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace

from book_ocr.contracts.structure import DocumentStructure, StructureNode
from book_ocr.recovery.document.flow.types import Cites, FlowRules, NumberKey, no_cites
from book_ocr.recovery.publication.vault.names import structure_roles
from book_ocr.recovery.publication.vault.notes.ownership import block_owners
from book_ocr.recovery.publication.vault.text.continuity import held_passages
from book_ocr.recovery.publication.vault.text.flow_units import flow_units
from book_ocr.recovery.publication.vault.types import FlowEntry, RenderBlock, Unit
from book_ocr.recovery.review.spans.markers import marker_layout_size

Href = Callable[[int], str]


@dataclass
class Span:
    """One contiguous run of blocks owned by one structure node."""

    node: StructureNode
    depth: int
    blocks: list[RenderBlock]


def prepare(blocks: list[RenderBlock], structure: DocumentStructure) -> list[RenderBlock]:
    """Relabel body lines that structure already called a heading, header, or page number."""
    roles = structure_roles(structure)
    prepared: list[RenderBlock] = []
    for block in blocks:
        role = roles.get(block.block_id, "")
        if role and block.role in ("body", "unknown"):
            prepared.append(replace(block, role=role))
        else:
            prepared.append(block)
    return prepared


def section_spans(blocks: list[RenderBlock], structure: DocumentStructure) -> list[Span]:
    """Each block belongs to the deepest node that has started by that block.

    A node's page range ends on the page before the heading that closes it, so
    the top of that page, above the closing heading, is still the node's text:
    the sentence that crosses the page break stays in the note where it starts.
    """
    owners, depth = block_owners(blocks, structure)
    return _spans(blocks, owners, depth)


def pack_span(
    span: Span,
    cap: int,
    href: Href,
    rules: FlowRules | None = None,
    numbers: Mapping[str, NumberKey] | None = None,
) -> list[list[Unit]]:
    """The span's units, packed into parts that stay under `cap` when they can."""
    return pack_flow(span, cap, href, rules, numbers)[0]


def pack_flow(
    span: Span,
    cap: int,
    href: Href,
    rules: FlowRules | None = None,
    numbers: Mapping[str, NumberKey] | None = None,
) -> tuple[list[list[Unit]], list[FlowEntry]]:
    """The packed parts of the span's flow, and the flow items they render."""
    units, entries = flow_units(span.blocks, href, rules, numbers)
    return pack(units, cap, rules.cites if rules is not None else no_cites), entries


def pack(units: list[Unit], cap: int, cites: Cites = no_cites) -> list[list[Unit]]:
    """Greedy parts. An atomic unit that does not fit starts a part and stays whole."""
    parts: list[list[Unit]] = []
    current: list[Unit] = []
    size = 0
    for unit in units:
        current, size = _place(parts, current, size, unit, cap, cites)
    if current:
        parts.append(current)
    return parts


def _place(
    parts: list[list[Unit]], current: list[Unit], size: int, unit: Unit, cap: int, cites: Cites
) -> tuple[list[Unit], int]:
    length = marker_layout_size(unit.text)
    if unit.splittable and length > cap:
        if current:
            parts.append(current)
        pieces = _split(unit, cap)
        parts.extend([piece] for piece in pieces[:-1])
        return [pieces[-1]], len(pieces[-1].text)
    if current and size + length > cap:
        current = _close_part(parts, current, unit, cites)
        size = sum(marker_layout_size(item.text) for item in current)
    current.append(unit)
    return current, size + length


def _close_part(
    parts: list[list[Unit]], current: list[Unit], unit: Unit, cites: Cites
) -> list[Unit]:
    """Close the part before ``unit``. A passage that ``unit`` finishes moves on with it."""
    held = held_passages(current, unit, cites)
    if len(held) == len(current):
        held = []
    parts.append([item for index, item in enumerate(current) if index not in held])
    return [current[index] for index in held]


def _split(unit: Unit, cap: int) -> list[Unit]:
    return [
        replace(
            unit,
            text=unit.text[start:end],
            splittable=False,
            keep_anchors=index == 0,
            text_range=(start, end),
        )
        for index, (start, end) in enumerate(_cuts(unit.text, cap))
    ]


def _cuts(text: str, cap: int) -> list[tuple[int, int]]:
    pieces: list[tuple[int, int]] = []
    start = 0
    while len(text) - start > cap:
        cut = text.rfind(" ", start, start + cap + 1)
        end = cut if cut > start else start + cap
        pieces.append((start, start + len(text[start:end].rstrip())))
        start = end
        while start < len(text) and text[start].isspace():
            start += 1
    if start < len(text):
        pieces.append((start, len(text)))
    return pieces


def _spans(
    blocks: list[RenderBlock], owners: list[StructureNode], depth: dict[str, int]
) -> list[Span]:
    spans: list[Span] = []
    for block, owner in zip(blocks, owners, strict=True):
        if spans and spans[-1].node.node_id == owner.node_id:
            spans[-1].blocks.append(block)
        else:
            spans.append(Span(owner, depth[owner.node_id], [block]))
    return spans
