"""Recover PDF evidence and OCR the visible material left for recognition."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from book_ocr.recovery.document.assets.boxes import Box, area
from book_ocr.recovery.document.structure.inventory import (
    caption_figure_number,
    caption_table_number,
)
from book_ocr.recovery.recognition.engines.protocol import EngineRead, Proposed
from book_ocr.recovery.recognition.hybrid import (
    HYBRID_STAGE,
    OCR_ENGINE,
    ORIGINAL,
    PDF_HIDDEN,
    PDF_NATIVE,
    PDF_SUSPECT,
    PDF_VISUAL,
)
from book_ocr.recovery.recognition.hybrid.geometry import bounds, cover, proposed
from book_ocr.recovery.recognition.hybrid.ink import clear, flatten, ink, ocr_input, window_of
from book_ocr.recovery.recognition.hybrid.native import NativeLine, native_lines
from book_ocr.recovery.recognition.hybrid.ocr import OcrPage, join_words, recognize
from book_ocr.recovery.recognition.hybrid.readings import write_streams
from book_ocr.recovery.recognition.hybrid.tables import Grid, grids, read_grid
from book_ocr.recovery.recognition.hybrid.visuals import (
    figures,
    placements,
    review_visuals,
    save_native,
    scan_sheet,
)

_OVERLAP = 0.45
_WORD_COVER = 0.65


@dataclass(frozen=True)
class Recovery:
    reads: dict[str, EngineRead]
    window: tuple[int, int, int, int] | None
    error: str | None
    native_assets: int


def recover(
    page: pymupdf.Page, render: np.ndarray, scale: float, language: str, engine: str, work: Path
) -> Recovery:
    grey = render if render.ndim == 2 else cv2.cvtColor(render, cv2.COLOR_BGR2GRAY)
    source = native_lines(page, grey, scale)
    native = _from(source, ORIGINAL)
    height, width = grey.shape
    images = placements(page, scale, width, height)
    mask = ink(grey)
    tables, rules = grids(grey)
    cleaned = flatten(grey)
    cleaned[rules] = 255
    # Keep native text on an image in the OCR window, so the two readings can be compared.
    masked = [line for line in native if not any(_overlaps(line, item.box) for item in images)]
    # OCR a mixed grid together if any grid ink remains after native cells are covered.
    masked = _maskable(mask & ~rules, masked, tables)
    input_image, window = ocr_input(cleaned, mask & ~rules, masked)
    reading = (
        recognize(input_image, window, language, page.rotation, scale) if window else OcrPage()
    )
    native_text = _with_tables(native, native, tables)
    ocr_text = _with_tables(_ocr_lines(reading, native, tables), reading.words, tables)
    evidence = [*native_text, *ocr_text]
    for grid in tables:
        if not any(item.kind == "table" and grid.contains(item) for item in evidence):
            ocr_text.append(proposed(grid.box, len(ocr_text), kind="table"))
    native_text, ocr_text = _captioned(native_text), _captioned(ocr_text)
    text = [*native_text, *ocr_text]
    sheet = scan_sheet(page, images, width, height)
    visual, native_images, unread = figures(grey, mask, text, images, sheet, scale)
    caption_candidates = _figure_captions(text)
    visual = review_visuals(visual, caption_candidates, width, height)
    native_assets = save_native(page, render, native_images, work)
    ocr_text.extend(
        proposed(box, index, kind="unknown") for index, box in enumerate(unread, len(ocr_text))
    )
    ocr_text.extend(_unread(mask, window, reading, native_text, ocr_text, visual))
    reads = {
        "native": _read(PDF_NATIVE, pymupdf.VersionBind, ORIGINAL, native_text),
        "hidden": _read(PDF_NATIVE, pymupdf.VersionBind, PDF_HIDDEN, _from(source, PDF_HIDDEN)),
        "suspect": _read(PDF_NATIVE, pymupdf.VersionBind, PDF_SUSPECT, _from(source, PDF_SUSPECT)),
        "ocr": _read(OCR_ENGINE, engine, ORIGINAL, ocr_text),
        "visuals": _read(PDF_VISUAL, None, ORIGINAL, visual),
    }
    write_streams(work, reads)
    return Recovery(reads, window, reading.error, native_assets)


def _maskable(mask: np.ndarray, native: list[Proposed], tables: list[Grid]) -> list[Proposed]:
    residual = mask.copy()
    clear(residual, (bounds(line) for line in native))
    mixed: list[Grid] = []
    for grid in tables:
        left, right = grid.xs[0] + 2, grid.xs[-1] - 2
        top, bottom = grid.ys[0] + 2, grid.ys[-1] - 2
        if np.count_nonzero(residual[top:bottom, left:right]) >= 24:
            mixed.append(grid)
    return [line for line in native if not any(grid.contains(line) for grid in mixed)]


def _overlaps(line: Proposed, box: Box) -> bool:
    return cover(bounds(line), box) >= _OVERLAP


def _from(items: list[NativeLine], variant: str) -> list[Proposed]:
    return [item.block for item in items if item.variant == variant]


def _read(engine: str, model: str | None, variant: str, blocks: Sequence[Proposed]) -> EngineRead:
    return EngineRead(engine, model, variant, HYBRID_STAGE, tuple(blocks))


def _figure_captions(items: list[Proposed]) -> list[Proposed]:
    found: list[Proposed] = []
    for item in items:
        if item.kind != "caption" or caption_figure_number(item.text) is None:
            continue
        if any(other.text == item.text and _overlaps(item, bounds(other)) for other in found):
            continue
        found.append(item)
    return found


def _captioned(items: list[Proposed]) -> list[Proposed]:
    return [
        replace(item, kind="caption") if item.kind == "body" and _caption(item.text) else item
        for item in items
    ]


def _caption(text: str) -> bool:
    label = caption_figure_number(text) or caption_table_number(text)
    if label is None:
        return False
    tail = text.split(label, 1)[1].strip()
    return not tail or not tail[0].islower()


def _with_tables(
    lines: list[Proposed], words: Sequence[Proposed], tables: list[Grid]
) -> list[Proposed]:
    output = [item for item in lines if not any(grid.contains(item) for grid in tables)]
    for grid in tables:
        table = read_grid(grid, words, len(output))
        if table is not None:
            output.append(table)
    return output


def _ocr_lines(reading: OcrPage, native: list[Proposed], tables: list[Grid]) -> list[Proposed]:
    # An OCR line may span a native passage and adjacent raster words. Keep the latter separate.
    lines: list[Proposed] = []
    for group in reading.groups:
        candidates = [word for word in group if not any(grid.contains(word) for grid in tables)]
        pieces: dict[int | None, list[Proposed]] = {}
        for word in candidates:
            index = _native_owner(word, native)
            pieces.setdefault(index, []).append(word)
        for piece in pieces.values():
            lines.append(join_words(piece, len(lines)))
    return lines


def _native_owner(word: Proposed, native: list[Proposed]) -> int | None:
    scores = (cover(bounds(word), bounds(line)) for line in native)
    score, index = max(((score, i) for i, score in enumerate(scores)), default=(0.0, 0))
    return index if score >= _WORD_COVER else None


def _unread(
    mask: np.ndarray,
    window: tuple[int, int, int, int] | None,
    reading: OcrPage,
    native: list[Proposed],
    ocr: list[Proposed],
    visual: list[Proposed],
) -> list[Proposed]:
    if window is None or (reading.lines and not reading.error):
        return []
    residual = mask.copy()
    # An engine failure leaves visual-looking areas eligible for review with the rest.
    covered = [*native, *ocr] if reading.error else [*native, *ocr, *visual]
    clear(residual, (bounds(item) for item in covered))
    gap = window_of(residual)
    if gap is None:
        return []
    box = Box(*(float(value) for value in gap))
    return [proposed(box, len(ocr), kind="unknown")] if area(box) else []
