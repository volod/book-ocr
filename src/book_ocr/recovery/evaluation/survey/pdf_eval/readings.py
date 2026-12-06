"""Normalize raw PDF converter output without inventing text, geometry, or a table grid."""

import math
from dataclasses import replace
from typing import Any

from book_ocr.recovery.evaluation.metrics.formulas.fidelity import looks_like_latex
from book_ocr.recovery.evaluation.metrics.layout.geometry import Box, nearest_links
from book_ocr.recovery.evaluation.metrics.submission import HypBlock
from book_ocr.recovery.recognition.engines.kinds import clean_kind_text
from book_ocr.recovery.recognition.engines.parse.docling import parse_docling
from book_ocr.recovery.recognition.grid import cells_of, table_from_text
from book_ocr.support.pdf import clean_pdf_text

_UNSTRUCTURED_LABELS = {
    "NarrativeText": "body",
    "ListItem": "body",
    "UncategorizedText": "body",
    "FigureCaption": "caption",
}
_DOCLING_IMAGE_PLACEHOLDER = "<!-- image -->"


def _inside(box: Box, width: int, height: int) -> Box | None:
    if 0 <= box.x0 < box.x1 <= width and 0 <= box.y0 < box.y1 <= height:
        return box
    return None


def _docling(raw: dict[str, Any], width: int, height: int) -> list[HypBlock]:
    blocks = []
    for item in parse_docling(raw, width, height):
        kind, text = clean_kind_text(item.kind, item.text)
        latex = item.formula.latex if item.formula else None
        blocks.append(
            HypBlock(
                f"block-{item.order}",
                kind,
                _inside(Box(item.x0, item.y0, item.x1, item.y1), width, height),
                item.order,
                text,
                latex if latex and looks_like_latex(latex) else None,
                cells_of(item.table) if item.table else None,
                None,
                item.formula.equation_number if item.formula else None,
            )
        )
    return blocks


def _pixel_box(coordinates: Any, width: int, height: int) -> Box | None:
    if not isinstance(coordinates, dict) or coordinates.get("system") != "PixelSpace":
        return None
    try:
        w, h = float(coordinates["layout_width"]), float(coordinates["layout_height"])
        if not (math.isfinite(w) and math.isfinite(h) and w > 0 and h > 0):
            return None
        xs, ys = zip(*[(float(x), float(y)) for x, y in coordinates["points"]], strict=True)
        if not all(math.isfinite(point) for point in (*xs, *ys)):
            return None
        box = Box(
            min(xs) * width / w, min(ys) * height / h, max(xs) * width / w, max(ys) * height / h
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    return _inside(box, width, height)


def _unstructured(raw: list[dict[str, Any]], width: int, height: int) -> list[HypBlock]:
    blocks = []
    for order, element in enumerate(raw):
        metadata = element.get("metadata") or {}
        label = element["type"]
        kind, text = clean_kind_text(_UNSTRUCTURED_LABELS.get(label, label), element["text"])
        html = metadata.get("text_as_html")
        table = table_from_text(html) if kind == "table" and html else None
        blocks.append(
            HypBlock(
                f"block-{order}",
                kind,
                _pixel_box(metadata.get("coordinates"), width, height),
                order,
                text,
                None,
                cells_of(table) if table else None,
                None,
                None,
            )
        )
    return blocks


def text_block(raw: str, *, read_tables: bool = False) -> list[HypBlock]:
    text = clean_pdf_text(raw)
    if not text:
        return []
    table = table_from_text(text) if read_tables else None
    return [
        HypBlock(
            "page", "body", None, 0, text, None, cells_of(table) if table else None, None, None
        )
    ]


def baseline_text(raw: str) -> str:
    """A Docling image placeholder does not constitute a page reading."""
    return clean_pdf_text(raw.replace(_DOCLING_IMAGE_PLACEHOLDER, ""))


def blocks_of(raw: dict[str, Any], width: int, height: int) -> list[HypBlock]:
    if "document" in raw:
        blocks = _docling(raw["document"], width, height)
    elif "elements" in raw:
        blocks = _unstructured(raw["elements"], width, height)
    else:
        return text_block(raw.get("text", ""), read_tables=True)
    figures = [(b.block_id, b.region) for b in blocks if b.kind == "figure" and b.region]
    captions = [(b.block_id, b.region) for b in blocks if b.kind == "caption" and b.region]
    links = nearest_links(figures, captions)
    return [replace(block, caption_id=links.get(block.block_id)) for block in blocks]
