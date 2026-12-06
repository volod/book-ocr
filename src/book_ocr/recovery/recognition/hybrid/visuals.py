"""Source-backed placements for PDF images and non-text regions of the render."""

from dataclasses import dataclass, replace
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from book_ocr.recovery.document.assets.boxes import (
    Box,
    area,
    edge_gap,
    pixel_box,
    span_limit,
    unite,
)
from book_ocr.recovery.document.assets.constants import (
    CAPTION_AMBIGUOUS_RATIO,
    CAPTION_GAP_FRAC,
    CAPTION_GAP_MAX_PX,
    CAPTION_GAP_MIN_PX,
)
from book_ocr.recovery.preprocess.images import write_png
from book_ocr.recovery.recognition.engines.protocol import Proposed
from book_ocr.recovery.recognition.hybrid.geometry import (
    asset_name,
    bounds,
    cover,
    pdf_box,
    proposed,
    shared,
)
from book_ocr.recovery.recognition.hybrid.ink import clear
from book_ocr.recovery.recognition.hybrid.scan_ink import split_scan_ink

_BACKGROUND_COVER = 0.70
_STANDALONE_COVER = 0.50
_MIN_SIDE = 0.022
_MIN_AREA = 0.0005
_MIN_COMPONENT_PIXELS = 30
_MIN_VISUAL_FRACTION = 0.25


@dataclass(frozen=True)
class Placement:
    box: Box
    xref: int


def scan_sheet(page: pymupdf.Page, images: list[Placement], width: int, height: int) -> Box | None:
    """Recognize a page-sized raster sheet, including scans with an ignored text layer."""
    if len(images) != 1 or area(images[0].box) < width * height * _BACKGROUND_COVER:
        return None
    if any(kind not in {"fill-image", "ignore-text"} for kind, _box in page.get_bboxlog()):
        return None
    return images[0].box


def placements(page: pymupdf.Page, scale: float, width: int, height: int) -> list[Placement]:
    return [
        Placement(
            pdf_box(pymupdf.Rect(info["bbox"]), page, scale, width, height), int(info["xref"])
        )
        for info in page.get_image_info(xrefs=True)
    ]


def figures(
    grey: np.ndarray,
    mask: np.ndarray,
    text: list[Proposed],
    images: list[Placement],
    sheet: Box | None,
    scale: float,
) -> tuple[list[Proposed], list[Placement], list[Box]]:
    residual = mask.copy()
    clear(residual, (bounds(line) for line in text))
    height, width = mask.shape
    page_area = width * height
    components = _components(residual)
    found: list[Box] = []
    extracted: list[Placement] = []
    for image in images:
        if not _illustration(image.box, components, page_area, grey, text):
            continue
        if any(cover(image.box, other) >= _BACKGROUND_COVER for other in found):
            continue
        found.append(image.box)
        extracted.append(image)
    found.extend(
        box
        for box in components
        if not any(cover(box, image) >= _STANDALONE_COVER for image in found)
        and (area(box) < page_area * _BACKGROUND_COVER or not _has_text(box, text))
    )
    unread: list[Box] = []
    if sheet is not None:
        found, unread = split_scan_ink(residual, found, text, sheet, scale)
    return _figure_blocks(found), extracted, unread


def _figure_blocks(found: list[Box]) -> list[Proposed]:
    return [proposed(box, index, kind="figure") for index, box in enumerate(found)]


def _components(mask: np.ndarray) -> list[Box]:
    height, width = mask.shape
    minimum = max(8, int(min(height, width) * _MIN_SIDE))
    # Join strokes in the same drawing, then tighten each proposal back to observed ink.
    gap = max(3, minimum // 3) | 1
    joined = cv2.morphologyEx(
        np.asarray(mask, dtype=np.uint8), cv2.MORPH_CLOSE, np.ones((gap, gap), dtype=np.uint8)
    )
    count, labels, stats, _centroids = cv2.connectedComponentsWithStats(joined)
    found = []
    for index, (x, y, w, h, _size) in enumerate(stats[1:count], 1):
        if min(w, h) < minimum or w * h < height * width * _MIN_AREA:
            continue
        patch = mask[y : y + h, x : x + w] & (labels[y : y + h, x : x + w] == index)
        ys, xs = np.nonzero(patch)
        if len(xs) >= _MIN_COMPONENT_PIXELS:
            found.append(
                Box(
                    float(x + xs.min()),
                    float(y + ys.min()),
                    float(x + xs.max() + 1),
                    float(y + ys.max() + 1),
                )
            )
    return found


def _illustration(
    box: Box, components: list[Box], page_area: int, grey: np.ndarray, text: list[Proposed]
) -> bool:
    size = area(box)
    if not page_area * _MIN_AREA <= size < page_area * _BACKGROUND_COVER:
        return False
    pieces = [candidate for candidate in components if cover(candidate, box) >= _STANDALONE_COVER]
    if pieces and shared(unite(pieces), box) >= size * _MIN_VISUAL_FRACTION:
        return True
    return not _has_text(box, text) and _differs_from_surroundings(grey, box)


def _has_text(box: Box, text: list[Proposed]) -> bool:
    return any(item.text and cover(bounds(item), box) >= _STANDALONE_COVER for item in text)


def _differs_from_surroundings(grey: np.ndarray, box: Box) -> bool:
    height, width = grey.shape
    inside = pixel_box(box, width, height)
    if inside is None:
        return False
    x0, y0, x1, y1 = inside
    # The center can be solid color even when local contrast sees only its corners.
    band = 4
    around = np.concatenate(
        (
            grey[max(0, y0 - band) : y0, x0:x1].ravel(),
            grey[y1 : min(height, y1 + band), x0:x1].ravel(),
            grey[y0:y1, max(0, x0 - band) : x0].ravel(),
            grey[y0:y1, x1 : min(width, x1 + band)].ravel(),
        )
    )
    if not around.size:
        return False
    return abs(float(np.median(grey[y0:y1, x0:x1])) - float(np.median(around))) >= 24


def save_native(
    page: pymupdf.Page, render: np.ndarray, placements: list[Placement], work: Path
) -> int:
    """Reuse decoded native pixels only when the complete placed patch matches exactly."""
    return sum(_save_one(page, render, item, work) for item in placements)


def _save_one(page: pymupdf.Page, render: np.ndarray, item: Placement, work: Path) -> bool:
    height, width = render.shape[:2]
    pixel = pixel_box(item.box, width, height)
    name = asset_name(item.box, width, height)
    if item.xref <= 0 or pixel is None or name is None:
        return False
    x0, y0, x1, y1 = pixel
    patch = render[y0:y1, x0:x1]
    try:
        pixmap = pymupdf.Pixmap(page.parent, item.xref)
    except (RuntimeError, ValueError):
        return False
    if (pixmap.width, pixmap.height) != (x1 - x0, y1 - y0):
        return False
    source = _pixels(pixmap, patch.ndim)
    if not np.array_equal(source, patch):
        return False
    write_png(work / name, source)
    return True


def _pixels(pixmap: pymupdf.Pixmap, render_dim: int) -> np.ndarray:
    colorspace = pymupdf.csGRAY if render_dim == 2 else pymupdf.csRGB
    if pixmap.colorspace != colorspace:
        pixmap = pymupdf.Pixmap(colorspace, pixmap)
    pixels = np.frombuffer(pixmap.samples, dtype=np.uint8)
    if pixmap.alpha:
        return np.empty((0,), dtype=np.uint8)
    if render_dim == 2:
        return pixels.reshape(pixmap.height, pixmap.width)
    return pixels.reshape(pixmap.height, pixmap.width, 3)[:, :, ::-1]


def review_visuals(
    visual: list[Proposed], captions: list[Proposed], width: int, height: int
) -> list[Proposed]:
    """Keep clipped boundaries or competing caption pairings visible in review."""
    return [
        replace(item, confidence=0.0)
        if _clipped(bounds(item), width, height)
        or _ambiguous(item, visual, captions, width, height)
        else item
        for item in visual
    ]


def _clipped(box: Box, width: int, height: int) -> bool:
    return min(box.x0, box.y0, width - box.x1, height - box.y1) <= 1.0


def _ambiguous(
    item: Proposed, visual: list[Proposed], captions: list[Proposed], width: int, height: int
) -> bool:
    limit = span_limit(width, height, CAPTION_GAP_FRAC, CAPTION_GAP_MIN_PX, CAPTION_GAP_MAX_PX)
    box = bounds(item)
    nearby = [(edge_gap(box, bounds(caption)), caption) for caption in captions]
    nearby = sorted((pair for pair in nearby if pair[0] <= limit), key=lambda pair: pair[0])
    if not nearby:
        return False
    gap, caption = nearby[0]
    plausible = max(1.0, gap) * CAPTION_AMBIGUOUS_RATIO
    if len(nearby) > 1 and nearby[1][0] <= plausible:
        return True
    return any(
        other is not item and edge_gap(bounds(other), bounds(caption)) <= plausible
        for other in visual
    )
