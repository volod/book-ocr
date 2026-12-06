"""A synthetic three-page pilot read by two planted engines, its true flow, and planted lanes.

The pages are the [planted flow pages](flow_pages.py). A layout engine returns their regions and
a line engine returns each text region again, a little inset, so the pre-draft merges two
readings as it does on a real pilot. ``TRUTH`` is the flow a reader meets on each page on its own
-- joins stop at the page edge -- and ``write_truth`` writes it as a version 2 reference. Three
more layout engines each plant one flow fault: alpha's tail opens with a capital (a split), eta
opens in lowercase after the open zeta (a join), and page 3 is read bottom first (a swap).
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from book_ocr.contracts.classes import (
    PAGE_CLASS_IDS,
    PageClassId,
    PilotPageEntry,
    PilotSelection,
    PlacedSignals,
)
from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.pipeline.source import sha256_file
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest, Proposed
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.recognize import recognition_stages
from book_ocr.recovery.stages.render import RenderStage
from book_ocr.support.fsutil import atomic_write_text
from book_ocr.testing.flow_pages import HEIGHT, LAYOUT, PAGES, WIDTH, Row

PAGE_CLASS: PageClassId = "multi_column"
LINE_ENGINE = "flow-lines"
LAYOUT_ENGINE = "flow-layout"
SPLIT_ENGINE = "flow-split"
JOIN_ENGINE = "flow-join"
SWAP_ENGINE = "flow-swap"
_INSET = 2.0

# Per page: item kind and the LAYOUT rows it holds, in the order a reader meets them.
TRUTH: dict[int, tuple[tuple[str, tuple[int, ...]], ...]] = {
    1: (
        ("heading", (0,)),
        ("passage", (1, 4)),
        ("figure", (2, 3)),
        ("passage", (5, 6)),
        ("passage", (9, 11)),
        ("table", (7, 8)),
        ("aside", (10,)),
        ("figure", (12, 13)),
        ("passage", (14,)),
    ),
    2: (
        ("passage", (0, 3)),
        ("table", (1, 2)),
        ("passage", (4,)),
        ("passage", (5,)),
        ("passage", (6, 7)),
    ),
    3: (("passage", (0,)), ("passage", (1,))),
}
_TABLES = {"mass | 12": [["mass", "12"]], "load | 40": [["load", "40"]]}


def _split(layout: dict[int, tuple[Row, ...]]) -> dict[int, tuple[Row, ...]]:
    return _retext(layout, 1, 4, "Past the figure without a break.")


def _join(layout: dict[int, tuple[Row, ...]]) -> dict[int, tuple[Row, ...]]:
    return _retext(layout, 2, 5, "eta passage begins here with a capital.")


def _swap(layout: dict[int, tuple[Row, ...]]) -> dict[int, tuple[Row, ...]]:
    return {**layout, 3: tuple(reversed(layout[3]))}


FAULTS: dict[str, Callable[[dict[int, tuple[Row, ...]]], dict[int, tuple[Row, ...]]]] = {
    SPLIT_ENGINE: _split,
    JOIN_ENGINE: _join,
    SWAP_ENGINE: _swap,
}


def _retext(
    layout: dict[int, tuple[Row, ...]], page: int, row: int, text: str
) -> dict[int, tuple[Row, ...]]:
    rows = list(layout[page])
    kind, x0, y0, x1, y1, _old = rows[row]
    rows[row] = (kind, x0, y0, x1, y1, text)
    return {**layout, page: tuple(rows)}


class PlantedReader:
    """One planted engine on one stage: the layout regions, or each text region as a line."""

    def __init__(self, engine_id: str, stage: str, layout: dict[int, tuple[Row, ...]]) -> None:
        self.engine_id = engine_id
        self.stages: tuple[str, ...] = (stage,)
        self._layout = layout

    def available(self) -> None:
        return None

    def open(self) -> None:
        return None

    def close(self) -> None:
        return None

    def read(self, request: EngineRequest, stage: str) -> EngineRead:
        page = int(request.image.parent.parent.name[1:])
        sx, sy = request.width / WIDTH, request.height / HEIGHT
        rows = self._layout.get(page, ())
        lines = stage == "ocr"
        inset = _INSET if lines else 0.0
        found = tuple(
            Proposed(
                "body" if lines else kind,
                order,
                (x0 + inset) * sx,
                (y0 + inset) * sy,
                (x1 - inset) * sx,
                (y1 - inset) * sy,
                text,
                None,
            )
            for order, (kind, x0, y0, x1, y1, text) in enumerate(rows)
            if not lines or text
        )
        return EngineRead(self.engine_id, "planted-1", request.variant, stage, found)


def planted_run(pdf: Path, out: Path, engine: str) -> Path:
    """One run of ``engine``: the layout reading, a planted fault, or the line reading."""
    stage = "ocr" if engine == LINE_ENGINE else "layout"
    layout = FAULTS[engine](LAYOUT) if engine in FAULTS else LAYOUT
    registry = StageRegistry(
        (
            RenderStage(),
            *recognition_stages(AdapterRegistry((PlantedReader(engine, stage, layout),))),
        )
    )
    stages = (
        BookStageSpec(name="render"),
        BookStageSpec(name=stage, params={"engine": engine}),
        BookStageSpec(name="blocks"),
    )
    request = RunRequest(source=pdf, pages=f"1-{PAGES}", stages=stages)
    return start_run(request, out / engine, registry).run_dir


def write_pilot(pdf: Path, path: Path) -> Path:
    """Freeze every planted page as the pilot, each representing the multi-column class."""
    signals = PlacedSignals.model_validate(
        {
            **dict.fromkeys(PlacedSignals.model_fields, 0),
            "gutter_side": "none",
            "image_rotation": None,
            "page_orientation": "portrait",
            "has_bleed": False,
            "column_count": 2,
        }
    )
    entries = [
        PilotPageEntry(
            pdf_page=number,
            page_id=page_id(number, PAGES),
            represents=PAGE_CLASS,
            classes=[PAGE_CLASS],
            primary=PAGE_CLASS,
            signals=signals,
        )
        for number in range(1, PAGES + 1)
    ]
    coverage = dict.fromkeys(PAGE_CLASS_IDS, 0) | {PAGE_CLASS: PAGES}
    selection = PilotSelection(
        schema_id="book-ocr.pilot-selection",
        schema_version="1.0.0",
        kind="book-ocr-pilot-selection",
        source_sha256=sha256_file(pdf),
        seed=1,
        size=PAGES,
        pages=entries,
        empty_classes=[name for name in PAGE_CLASS_IDS if name != PAGE_CLASS],
        unfilled_classes=[],
        coverage=coverage,
    )
    atomic_write_text(path, selection.model_dump_json(indent=2) + "\n")
    return path


def truth_page(number: int) -> dict[str, Any]:
    """The planted page ``number`` as a version 2 reference page."""
    rows = LAYOUT[number]
    items = [
        {
            "item_id": f"i{index:04d}",
            "kind": kind,
            "blocks": [_truth_block(number, row, rows) for row in members],
        }
        for index, (kind, members) in enumerate(TRUTH[number], start=1)
    ]
    return {
        "reference_version": 2,
        "pdf_page": number,
        "page_class": PAGE_CLASS,
        "printed_page": None,
        "width": WIDTH,
        "height": HEIGHT,
        "items": items,
    }


def _truth_block(number: int, row: int, rows: tuple[Row, ...]) -> dict[str, Any]:
    kind, x0, y0, x1, y1, text = rows[row]
    block: dict[str, Any] = {
        "block_id": f"t{number}-{row:02d}",
        "kind": kind,
        "region": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
        "text": text,
    }
    if kind == "table":
        block["table"] = {"rows": _TABLES[text]}
    if kind == "figure" and row + 1 < len(rows) and rows[row + 1][0] == "caption":
        block["caption_id"] = f"t{number}-{row + 1:02d}"
    return block


def write_truth(directory: Path) -> Path:
    """The true flow of every planted page under ``directory/pages``."""
    for number in range(1, PAGES + 1):
        path = directory / "pages" / f"{page_id(number, PAGES)}.json"
        atomic_write_text(path, json.dumps(truth_page(number), indent=2) + "\n")
    return directory
