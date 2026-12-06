"""Merge PDF and OCR evidence only where they read the same rendered passage."""

from collections.abc import Sequence
from dataclasses import replace

from book_ocr.recovery.document.assets.boxes import area
from book_ocr.recovery.ledger.group import Assembly, Tagged
from book_ocr.recovery.ledger.reading import Placed, arrange
from book_ocr.recovery.recognition.engines.protocol import Proposed
from book_ocr.recovery.recognition.hybrid import (
    AUDIT_VARIANTS,
    OCR_ENGINE,
    ORIGINAL,
    PARTIAL_OCR,
    PDF_HIDDEN,
    PDF_NATIVE,
    PDF_VISUAL,
)
from book_ocr.recovery.recognition.hybrid.geometry import bounds, cover

_MIN_MATCH = 0.45
_NATIVE_REPEAT = 0.9


def hybrid_assemblies(tagged: Sequence[Tagged], height: int) -> list[Assembly]:
    groups: list[list[Tagged]] = []
    for item in tagged:
        if item.engine == PDF_NATIVE and item.variant == ORIGINAL:
            _add_native(item, groups)
    for item in tagged:
        if item.engine == OCR_ENGINE:
            _add_ocr(item, groups)
    for item in tagged:
        if item.variant in AUDIT_VARIANTS:
            _add_audit(item, groups)
        elif item.engine == PDF_VISUAL:
            groups.append([item])
    placed = [_placed(group[0].proposed) for group in groups]
    return [
        Assembly(tuple(groups[group.lines[0]]), False, group.kind)
        for group in arrange([], placed, page_height=height)
    ]


def _add_native(item: Tagged, groups: list[list[Tagged]]) -> None:
    for group in groups:
        current = group[0]
        if current.proposed.text == item.proposed.text and (
            _overlap(item.proposed, current.proposed) >= _NATIVE_REPEAT
        ):
            return
    groups.append([item])


def _add_ocr(item: Tagged, groups: list[list[Tagged]]) -> None:
    target = _match(
        item, [group for group in groups if group[0].engine == PDF_NATIVE and len(group) == 1]
    )
    if target is not None:
        target.append(item)
        return
    partial = _partial_match(item, groups)
    if partial is not None:
        partial.append(replace(item, variant=PARTIAL_OCR))
    else:
        groups.append([item])


def _partial_match(item: Tagged, groups: list[list[Tagged]]) -> list[Tagged] | None:
    source = item.proposed
    if not source.text or source.kind == "table":
        return None
    snippet = f" {' '.join(source.text.split())} "
    for group in groups:
        owner = group[0]
        if owner.engine != PDF_NATIVE or cover(bounds(source), bounds(owner.proposed)) < 0.8:
            continue
        text = f" {' '.join(owner.proposed.text.split())} "
        if snippet in text:
            return group
    return None


def _add_audit(item: Tagged, groups: list[list[Tagged]]) -> None:
    target = _match(item, [group for group in groups if group[0].proposed.text], audit=True)
    if target is not None:
        target.append(item)
        return
    kind = "ornament" if item.variant == PDF_HIDDEN else "unknown"
    # The placeholder is what downstream stages can adopt if the PDF layer supplied no reading.
    blank = replace(
        item,
        engine=PDF_VISUAL,
        model=None,
        variant=ORIGINAL,
        proposed=replace(item.proposed, text="", kind=kind),
    )
    groups.append([blank, replace(item, proposed=replace(item.proposed, kind=kind))])


def _match(item: Tagged, groups: list[list[Tagged]], *, audit: bool = False) -> list[Tagged] | None:
    source = item.proposed
    if not source.text:
        return None
    scored = [(_score(source, group[0].proposed, audit), i) for i, group in enumerate(groups)]
    score, index = max(scored, default=(0.0, 0))
    return groups[index] if score >= _MIN_MATCH else None


def _score(left: Proposed, right: Proposed, audit: bool) -> float:
    if (left.kind == "table") != (right.kind == "table"):
        return 0.0
    if audit:
        return _overlap(left, right)
    return min(cover(bounds(left), bounds(right)), cover(bounds(right), bounds(left)))


def _overlap(left: Proposed, right: Proposed) -> float:
    a, b = bounds(left), bounds(right)
    return cover(a, b) if area(a) <= area(b) else cover(b, a)


def _placed(item: Proposed) -> Placed:
    return Placed(item.kind, item.order, item.x0, item.y0, item.x1, item.y1, item.text)
