"""Paired control measurements against planted text, geometry, column order, and table cells."""

from collections.abc import Sequence
from typing import Any

from book_ocr.recovery.evaluation.metrics.layout.geometry import (
    intersection_over_union,
    rank_agreement,
)
from book_ocr.recovery.evaluation.metrics.layout.tables import Cell, table_similarity
from book_ocr.recovery.evaluation.metrics.submission import HypBlock
from book_ocr.testing.pdf_recognition import COLUMN_ORDER, LINES, TABLE, TABLE_BOX

# Text boxes may follow tight ink bounds, while the control boxes surround the glyphs.
_MIN_IOU = 0.35
_TABLE = tuple(tuple(Cell(text) for text in row) for row in TABLE)


def _norm(text: str) -> str:
    return " ".join(text.split())


def _measure_lines(
    blocks: Sequence[HypBlock], body: str, form: str
) -> tuple[dict[str, Any], float | None]:
    positions = []
    coverage = {}
    for expected, index in enumerate(COLUMN_ORDER):
        line = LINES[index]
        text = _norm(line.text)
        position = body.find(text)
        if position >= 0:
            positions.append((expected, position))
        overlaps = [
            intersection_over_union(line.box, block.region)
            for block in blocks
            if block.region is not None and text in _norm(block.text)
        ]
        iou = max(overlaps, default=0.0)
        coverage[f"{line.column}-{line.baseline}"] = {
            "source": "raster"
            if form == "raster" or (form == "mixed" and line.column == "right")
            else "native",
            "copies": body.count(text),
            "iou": round(iou, 4),
            "mapped": iou >= _MIN_IOU,
        }
    return coverage, rank_agreement(positions)


def measure_control(blocks: Sequence[HypBlock], form: str) -> dict[str, Any]:
    """Keep failures distinguishable from wrong regions, duplicated text, or missing grids."""
    body = _norm(" ".join(block.text for block in blocks))
    coverage, order = _measure_lines(blocks, body, form)
    tables = [
        (intersection_over_union(TABLE_BOX, b.region) if b.region else 0.0, b.table)
        for b in blocks
        if b.table is not None
    ]
    iou, grid = max(tables, key=lambda item: item[0]) if tables else (0.0, None)
    return {
        "lines": coverage,
        "order_agreement": order,
        "table_source": "native" if form == "native" else "raster",
        "table_words_recovered": bool(
            all(_norm(cell) in body.split() for row in TABLE for cell in row)
        ),
        "table_iou": round(iou, 4),
        "table_similarity": table_similarity(_TABLE, grid) if grid else None,
        "table_grid_exact": grid == _TABLE,
        "table_exact": grid == _TABLE and iou >= _MIN_IOU,
    }


def raster_prose_qualified(check: dict[str, Any]) -> bool:
    """Require single recovery and source grounding for every line in visible column order."""
    return check["order_agreement"] == 1.0 and all(
        row["copies"] == 1 and row["mapped"] for row in check["lines"].values()
    )
