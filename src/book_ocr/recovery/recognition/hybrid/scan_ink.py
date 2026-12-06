"""Separate unread print and scan edges from residual illustration ink."""

from collections import defaultdict
from collections.abc import Sequence

import cv2
import numpy as np

from book_ocr.recovery.document.assets.boxes import Box, pixel_box
from book_ocr.recovery.recognition.engines.protocol import Proposed
from book_ocr.recovery.recognition.hybrid.geometry import bounds, cover
from book_ocr.recovery.recognition.hybrid.ink import clear

_MIN_GLYPHS = 4
_MIN_DOTS = 6
_MIN_GLYPH_PIXELS = 4
_MIN_DOT_PIXELS = 2
_MIN_GLYPH_HEIGHT = 0.28
_MAX_GLYPH_HEIGHT = 1.65
_MAX_GLYPH_WIDTH = 1.65
_MAX_DOT_HEIGHT = 0.32
_MAX_DOT_WIDTH = 0.45
_TEXT_INK_FRACTION = 0.30
_DOT_INK_FRACTION = 0.12
_WORD_INK_FRACTION = 0.45
_COMPACT_INK_FRACTION = 0.55
_NARROW_INK_FRACTION = 0.70
_PERIODIC_INK_FRACTION = 0.16
_OCR_LINE_OVERLAP = 0.22
_BROAD_STROKE_SIDE = 2.4
_BROAD_STROKE_FRACTION = 0.32
_MIN_WORD_HEIGHT = 0.42
_MAX_WORD_WIDTH = 5.5
_MAX_COMPACT_HEIGHT = 2.6
_MAX_COMPACT_WIDTH = 4
_MAX_NARROW_WIDTH = 7
_BASELINE_TOLERANCE = 0.60
_BASELINE_SPLIT = 0.32
_MIN_WORD_ROW_PITCH = 0.65
_MIN_PERIODIC_ROW_PITCH = 0.70
_MAX_ROW_PITCH = 2.8
_ROW_PITCH_TOLERANCE = 0.40
_ANCHOR_REACH_X = 1.2
_ANCHOR_REACH_Y = 0.32
_CORNER_WIDTH = 0.26
_CORNER_DEPTH = 0.14
_EDGE_STRIP_WIDTH = 0.12
_EDGE_TOUCH = 0.01
_MARGIN_RULE_HEIGHT = 0.05
_INNER_GUTTER = 0.16
_GUTTER_LENGTH = 0.45
_DEFAULT_GLYPH_POINTS = 11


def split_scan_ink(
    residual: np.ndarray,
    components: list[Box],
    text: Sequence[Proposed],
    sheet: Box,
    scale: float,
) -> tuple[list[Box], list[Box]]:
    """Account for every candidate, then find missed lines below the figure-size floor."""
    glyph_height = _glyph_height(text, scale)
    lines = [bounds(line) for line in text if line.kind == "body"]
    figures: list[Box] = []
    unread: list[Box] = []
    for box in components:
        target = (
            unread
            if _scan_edge(box, sheet) or _printed(residual, box, glyph_height, lines)
            else figures
        )
        target.append(box)
    remaining = residual.copy()
    clear(remaining, components)
    unread.extend(_small_lines(remaining, glyph_height))
    return figures, unread


def _glyph_height(text: Sequence[Proposed], scale: float) -> float:
    # A render with no readable lines can still have text. Scale the fallback to 11 pt.
    default = scale * _DEFAULT_GLYPH_POINTS
    heights = [
        line.y1 - line.y0
        for line in text
        if line.kind == "body"
        and line.x1 - line.x0 >= 2 * (line.y1 - line.y0)
        and default / 2 <= line.y1 - line.y0 <= default * 2
    ]
    return max(5.0, float(np.median(heights)) if heights else default)


def _scan_edge(box: Box, sheet: Box) -> bool:
    width, height = sheet.x1 - sheet.x0, sheet.y1 - sheet.y0
    w, h = box.x1 - box.x0, box.y1 - box.y0
    x_gap = min(box.x0 - sheet.x0, sheet.x1 - box.x1)
    y_gap = min(box.y0 - sheet.y0, sheet.y1 - box.y1)
    clipped = min(width, height) * _EDGE_TOUCH
    corner = x_gap + w <= width * _CORNER_WIDTH and y_gap + h <= height * _CORNER_DEPTH
    side_bleed = x_gap <= clipped and w <= width * _EDGE_STRIP_WIDTH
    margin_rule = y_gap <= clipped and h <= height * _MARGIN_RULE_HEIGHT
    gutter = (
        x_gap <= width * _INNER_GUTTER
        and h >= height * _GUTTER_LENGTH
        and w <= width * _EDGE_STRIP_WIDTH
    )
    return corner or side_bleed or margin_rule or gutter


def _printed(mask: np.ndarray, box: Box, height: float, lines: list[Box]) -> bool:
    pixels = pixel_box(box, mask.shape[1], mask.shape[0])
    if pixels is None:
        return False
    x0, y0, x1, y1 = pixels
    stats = _stats(mask[y0:y1, x0:x1])
    _x, y, widths, heights, counts = stats.T
    glyphs, dots = _glyphs_and_dots(stats, height)
    total = counts.sum()
    # Connected axes, curves and drawing strokes can carry lettering of their own.
    broad = (widths >= height * _BROAD_STROKE_SIDE) & (heights >= height * _BROAD_STROKE_SIDE)
    if counts[broad].sum() >= total * _BROAD_STROKE_FRACTION:
        return False
    bases = y + heights
    if counts[dots].sum() >= total * _DOT_INK_FRACTION and _aligned(bases[dots], height, _MIN_DOTS):
        return True
    print_ink = counts[glyphs | dots].sum() / total
    if print_ink >= _TEXT_INK_FRACTION and _aligned(bases[glyphs], height, _MIN_GLYPHS):
        return True
    words = (heights >= height * _MIN_WORD_HEIGHT) & (heights <= height * _MAX_GLYPH_HEIGHT)
    words &= (widths > height * _MAX_GLYPH_WIDTH) & (widths <= height * _MAX_WORD_WIDTH)
    if counts[words].sum() >= total * _WORD_INK_FRACTION and _word_rows(bases[words], height):
        return True
    return _text_fragment(box, height, lines, float(print_ink), bases[glyphs | dots])


def _text_fragment(
    box: Box, height: float, lines: list[Box], print_ink: float, baselines: np.ndarray
) -> bool:
    w, h = box.x1 - box.x0, box.y1 - box.y0
    compact = (
        h <= height * _MAX_COMPACT_HEIGHT
        and w <= height * _MAX_COMPACT_WIDTH
        and print_ink >= _COMPACT_INK_FRACTION
    )
    if compact and _aligned(baselines, height, 2):
        return True
    narrow = w <= height * _MAX_NARROW_WIDTH and print_ink >= _NARROW_INK_FRACTION
    if narrow and len(baselines) >= _MIN_GLYPHS:
        return True
    if print_ink >= _PERIODIC_INK_FRACTION and _periodic(baselines, height):
        return True
    return h <= height * _MAX_ROW_PITCH and any(
        cover(box, line) >= _OCR_LINE_OVERLAP for line in lines
    )


def _word_rows(baselines: np.ndarray, height: float) -> bool:
    # Low-resolution bold type can join a whole word into a single component.
    gaps = np.diff(np.sort(baselines))
    return bool(np.any((gaps >= height * _MIN_WORD_ROW_PITCH) & (gaps <= height * _MAX_ROW_PITCH)))


def _periodic(baselines: np.ndarray, height: float) -> bool:
    """Measure repeat spacing between occupied baselines in a multiline patch."""
    if len(baselines) < 3 * _MIN_GLYPHS:
        return False
    offsets = np.sort(baselines)
    bands = np.split(offsets, np.flatnonzero(np.diff(offsets) > height * _BASELINE_SPLIT) + 1)
    centers = [float(np.median(band)) for band in bands if len(band) >= _MIN_GLYPHS]
    gaps = np.diff(centers)
    left, right = gaps[:-1], gaps[1:]
    return bool(
        np.any(
            (left >= height * _MIN_PERIODIC_ROW_PITCH)
            & (left <= height * _MAX_ROW_PITCH)
            & (abs(left - right) <= height * _ROW_PITCH_TOLERANCE)
        )
    )


def _aligned(baselines: np.ndarray, height: float, minimum: int) -> bool:
    if len(baselines) < minimum:
        return False
    ordered = np.sort(baselines)
    # A baseline tolerates descending glyphs and the slope of a photographed page.
    spread = ordered[minimum - 1 :] - ordered[: 1 - minimum]
    return bool(np.any(spread <= height * _BASELINE_TOLERANCE))


def _stats(mask: np.ndarray) -> np.ndarray:
    _count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(
        np.asarray(mask, dtype=np.uint8)
    )
    return np.asarray(stats[1:])


def _glyphs_and_dots(stats: np.ndarray, height: float) -> tuple[np.ndarray, np.ndarray]:
    _x, _y, widths, heights, counts = stats.T
    glyphs = (
        (heights >= height * _MIN_GLYPH_HEIGHT)
        & (heights <= height * _MAX_GLYPH_HEIGHT)
        & (widths <= height * _MAX_GLYPH_WIDTH)
        & (counts >= _MIN_GLYPH_PIXELS)
    )
    dots = (
        (heights <= height * _MAX_DOT_HEIGHT)
        & (widths <= height * _MAX_DOT_WIDTH)
        & (counts >= _MIN_DOT_PIXELS)
    )
    return glyphs, dots


def _small_lines(mask: np.ndarray, height: float) -> list[Box]:
    stats = _stats(mask)
    glyphs, dots = _glyphs_and_dots(stats, height)
    candidates = stats[glyphs | dots]
    if len(candidates) < _MIN_GLYPHS:
        return []
    x, y, width, tall, _count = candidates.T
    xs, ys = x + width // 2, y + tall - 1
    anchors = np.zeros(mask.shape, dtype=np.uint8)
    anchors[ys, xs] = 1
    reach = (max(3, int(height * _ANCHOR_REACH_Y)) | 1, max(7, int(height * _ANCHOR_REACH_X)) | 1)
    joined = cv2.dilate(anchors, np.ones(reach, dtype=np.uint8))
    _count, labels = cv2.connectedComponents(joined)
    groups: dict[int, list[int]] = defaultdict(list)
    for index, label in enumerate(labels[ys, xs]):
        groups[int(label)].append(index)
    is_glyph = glyphs[glyphs | dots]
    return [
        _line_box(candidates[group])
        for group in groups.values()
        if is_glyph[group].sum() >= _MIN_GLYPHS or (~is_glyph[group]).sum() >= _MIN_DOTS
    ]


def _line_box(stats: np.ndarray) -> Box:
    x, y, width, height, _count = stats.T
    return Box(float(x.min()), float(y.min()), float((x + width).max()), float((y + height).max()))
