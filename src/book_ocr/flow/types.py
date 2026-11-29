"""The blocks the flow builder reads and the items it returns.

A flow block is the smallest view of a recognized block that the joins need:
where it sits, what it says, and what it is. The vault, the corpus, and the
pilot pre-draft each adapt their own block type to it, so one rule decides
order and joins for all three.
"""

from collections.abc import Callable
from dataclasses import dataclass

# (kind, canonical number): ("figure", "10-33"), ("table", "2-1"), ("equation", "4-7").
NumberKey = tuple[str, str]
Cites = Callable[[str], frozenset[NumberKey]]


def no_cites(_text: str) -> frozenset[NumberKey]:
    """A reader with no grammar finds no citation, so no asset moves."""
    return frozenset()


@dataclass(frozen=True, slots=True)
class FlowBlock:
    """One block in reading order, as the flow builder sees it."""

    key: str
    pdf_page: int
    role: str
    text: str
    # x0, y0, x1, y1 on the rendered page, and that page's width.
    box: tuple[float, float, float, float] | None
    page_width: float
    # A finished region: it joins the next body line only across a hyphen.
    paragraph: bool = False
    # The figure, table, or equation number this block prints, when one is known.
    number: NumberKey | None = None


@dataclass(frozen=True, slots=True)
class FlowItem:
    """One item a reader meets: a passage, a list, a heading, a formula, a table, a figure.

    ``runs`` are block indexes into the builder's input. A passage holds one run
    per joined fragment, a list one run per entry, and every other item one run.
    """

    kind: str
    runs: tuple[tuple[int, ...], ...]
    joins: tuple[str, ...] = ()
    moved: bool = False
    flags: tuple[str, ...] = ()

    @property
    def members(self) -> tuple[int, ...]:
        """Every block index of the item, in reading order."""
        return tuple(index for run in self.runs for index in run)


@dataclass(frozen=True, slots=True)
class FlowRules:
    """What the builder needs beyond geometry: how to find a citation, and whether to join."""

    cites: Cites = no_cites
    # False on an index: its entries end without a full stop and are never one passage.
    joins: bool = True
    # Pages scanned turned (upside down or sideways): their boxes are not in reading frame,
    # so no join or move reads geometry there.
    turned: frozenset[int] = frozenset()
