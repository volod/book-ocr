"""Recover conservative, fully ruled rectangular grids from page pixels."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import cv2
import numpy as np

from book_ocr.contracts.blocks import TableCell, TableReading
from book_ocr.recovery.document.assets.boxes import Box, center
from book_ocr.recovery.recognition.engines.protocol import Proposed
from book_ocr.recovery.recognition.hybrid.geometry import bounds, proposed

_MIN_CELLS = 2
_RULE_FRACTION = 0.045
_CROSSING_FRACTION = 0.9


@dataclass(frozen=True)
class Grid:
    xs: tuple[int, ...]
    ys: tuple[int, ...]

    @property
    def box(self) -> Box:
        return Box(self.xs[0], self.ys[0], self.xs[-1], self.ys[-1])

    def contains(self, reading: Proposed) -> bool:
        x, y = center(bounds(reading))
        return self.xs[0] < x < self.xs[-1] and self.ys[0] < y < self.ys[-1]


def grids(grey: np.ndarray) -> tuple[list[Grid], np.ndarray]:
    """Return closed grids and the grid-line pixels to erase before OCR."""
    height, width = grey.shape
    neighbourhood = min(101, max(3, min(height, width) // 12)) | 1
    dark = cv2.adaptiveThreshold(
        grey, 1, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, neighbourhood, 15
    )
    min_rule = max(12, int(min(height, width) * _RULE_FRACTION))
    horizontal = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((1, min_rule), np.uint8))
    vertical = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((min_rule, 1), np.uint8))
    combined = cv2.bitwise_or(horizontal, vertical)
    count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(combined)
    rules = np.zeros_like(dark, dtype=bool)
    found = []
    for x, y, w, h, _size in stats[1:count]:
        if min(w, h) < min_rule:
            continue
        grid = _grid(horizontal, vertical, int(x), int(y), int(w), int(h))
        if grid is not None:
            found.append(grid)
            rules[y : y + h, x : x + w] |= combined[y : y + h, x : x + w].astype(bool)
    # Include the antialiased edges of the identified rules in the OCR mask.
    return found, cv2.dilate(rules.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)


def _grid(
    horizontal: np.ndarray, vertical: np.ndarray, x: int, y: int, w: int, h: int
) -> Grid | None:
    ys = _axes(horizontal[y : y + h, x : x + w].sum(axis=1) >= w * _CROSSING_FRACTION, y)
    xs = _axes(vertical[y : y + h, x : x + w].sum(axis=0) >= h * _CROSSING_FRACTION, x)
    if len(ys) <= _MIN_CELLS or len(xs) <= _MIN_CELLS:
        return None
    return Grid(xs, ys)


def _axes(rows: np.ndarray, offset: int) -> tuple[int, ...]:
    indices = np.flatnonzero(rows)
    groups = np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1)
    return tuple(offset + int(group[len(group) // 2]) for group in groups if len(group))


def read_grid(grid: Grid, readings: Sequence[Proposed], order: int) -> Proposed | None:
    in_grid = [item for item in readings if grid.contains(item)]
    if not in_grid:
        return None
    rows = [
        [_cell(in_grid, Box(left, top, right, bottom)) for left, right in pairwise(grid.xs)]
        for top, bottom in pairwise(grid.ys)
    ]
    plain = "\n".join(" | ".join(cell.text for cell in row) for row in rows)
    item = proposed(grid.box, order, plain, "table")
    return Proposed(
        item.kind,
        item.order,
        item.x0,
        item.y0,
        item.x1,
        item.y1,
        item.text,
        item.confidence,
        table=TableReading(rows=rows),
    )


def _cell(readings: list[Proposed], box: Box) -> TableCell:
    return TableCell(
        text=" ".join(
            item.text
            for item in sorted(readings, key=lambda item: (item.y0, item.x0))
            if _inside(item, box)
        )
    )


def _inside(item: Proposed, box: Box) -> bool:
    x, y = center(bounds(item))
    return box.x0 <= x < box.x1 and box.y0 <= y < box.y1
