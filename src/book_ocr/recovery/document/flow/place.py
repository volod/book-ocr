"""Move a cited table, figure, or numbered formula to follow the passage that first cites it.

The citing passage must hold text on the asset's page or the page before it.
The running index line a layout engine folded into a passage is not a citation.
An asset no passage there cites stays beside the passage it was printed with.
A number two assets share moves neither, and a cited one is flagged. A formula
that a passage leads into (an open one or one ending in a colon), or that a
lowercase passage continues, is part of its sentence and stays.
"""

from collections import Counter
from dataclasses import replace

from book_ocr.recovery.document.flow.constants import CITATION_PAGE_REACH, PLACEMENT_UNCLEAR
from book_ocr.recovery.document.flow.lines import ends_sentence, without_index_echo
from book_ocr.recovery.document.flow.types import Cites, FlowBlock, FlowItem, NumberKey

_NUMBER_KIND = {"figure": "figure", "table": "table", "formula": "equation"}


def place_assets(
    blocks: list[FlowBlock],
    items: list[FlowItem],
    cites: Cites,
    turned: frozenset[int] = frozenset(),
) -> list[FlowItem]:
    """The flow with each cited asset after its first citing passage.

    An asset on a page in ``turned`` stays where the engine read it.
    """
    keys = {
        index: None if blocks[item.members[0]].pdf_page in turned else _key(blocks, item)
        for index, item in enumerate(items)
    }
    cited = {
        index: cites(without_index_echo(" ".join(blocks[m].text for m in item.members)))
        for index, item in enumerate(items)
        if item.kind == "passage"
    }
    targets, flagged = _decide(blocks, items, keys, cited)
    return _rebuild(items, targets, flagged)


def _decide(
    blocks: list[FlowBlock],
    items: list[FlowItem],
    keys: dict[int, NumberKey | None],
    cited: dict[int, frozenset[NumberKey]],
) -> tuple[dict[int, int], set[int]]:
    """Asset index to the passage it follows, and the assets left in place with a flag."""
    shared = Counter(key for key in keys.values() if key is not None)
    targets: dict[int, int] = {}
    flagged: set[int] = set()
    for index, key in keys.items():
        target = None if key is None else _first_citation(blocks, items, cited, index, key)
        if key is None or target is None:
            continue
        if shared[key] > 1:
            flagged.add(index)
        elif not _bound(blocks, items, index) and _passage_before(items, index) != target:
            targets[index] = target
    return targets, flagged


def _key(blocks: list[FlowBlock], item: FlowItem) -> NumberKey | None:
    kind = _NUMBER_KIND.get(item.kind)
    if kind is None:
        return None
    for member in item.members:
        number = blocks[member].number
        if number is not None and number[0] == kind:
            return number
    return None


def _first_citation(
    blocks: list[FlowBlock],
    items: list[FlowItem],
    cited: dict[int, frozenset[NumberKey]],
    index: int,
    key: NumberKey,
) -> int | None:
    page = blocks[items[index].members[0]].pdf_page
    reach = range(page - CITATION_PAGE_REACH, page + 1)
    for passage, keys in cited.items():
        if key not in keys:
            continue
        pages = {blocks[member].pdf_page for member in items[passage].members}
        if any(number in pages for number in reach):
            return passage
    return None


def _bound(blocks: list[FlowBlock], items: list[FlowItem], index: int) -> bool:
    """A formula inside its sentence: led into by a passage that has not ended, ``is:`` included,
    or continued in lowercase."""
    if items[index].kind != "formula":
        return False
    before = next((item for item in reversed(items[:index]) if item.kind != "furniture"), None)
    lead = blocks[before.members[-1]].text if before is not None else ""
    if before is not None and before.kind == "passage" and not ends_sentence(lead):
        return True
    after = items[index + 1] if index + 1 < len(items) else None
    if after is not None and after.kind == "passage":
        opening = blocks[after.members[0]].text.lstrip()
        return bool(opening) and opening[0].islower()
    return False


def _passage_before(items: list[FlowItem], index: int) -> int | None:
    for cursor in range(index - 1, -1, -1):
        if items[cursor].kind == "passage":
            return cursor
    return None


def _rebuild(items: list[FlowItem], targets: dict[int, int], flagged: set[int]) -> list[FlowItem]:
    following: dict[int, list[int]] = {}
    for asset, passage in targets.items():
        following.setdefault(passage, []).append(asset)
    out: list[FlowItem] = []
    for index, item in enumerate(items):
        if index in targets:
            continue
        out.append(
            replace(item, flags=(*item.flags, PLACEMENT_UNCLEAR)) if index in flagged else item
        )
        for asset in following.get(index, []):
            out.append(replace(items[asset], moved=True))
    return out
