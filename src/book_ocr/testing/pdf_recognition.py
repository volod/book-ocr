"""Paired born-digital, scanned, and mixed PDFs with planted reading order and geometry."""

from dataclasses import dataclass
from pathlib import Path

import pymupdf

from book_ocr.recovery.evaluation.metrics.layout.geometry import Box

WIDTH_PT = 612
HEIGHT_PT = 792
SCAN_DPI = 200
FORMS = ("native", "raster", "mixed")
TABLE = (("Axis", "Limit", "Fault"), ("Pitch", "42", "Open"), ("Roll", "17", "Clear"))
TABLE_BOX = Box(92, 430, 520, 520)
MIXED_RASTER_BOX = (300, 120, 580, 350)
MIXED_TABLE_BOX = (75, 395, 540, 545)


@dataclass(frozen=True)
class PlantedLine:
    text: str
    x: int
    baseline: int
    column: str

    @property
    def box(self) -> Box:
        width = pymupdf.get_text_length(self.text, fontname="helv", fontsize=12)
        return Box(self.x, self.baseline - 13, self.x + width, self.baseline + 4)


# Deliberately put PDF text in row-major insertion order. The visible columns read down first.
LINES = (
    PlantedLine("Copper beacon marks the harbor.", 66, 165, "left"),
    PlantedLine("Silver compass tracks the ridge.", 344, 165, "right"),
    PlantedLine("Amber signal crosses the valley.", 66, 265, "left"),
    PlantedLine("Violet lantern lights the summit.", 344, 265, "right"),
)
COLUMN_ORDER = tuple(sorted(range(len(LINES)), key=lambda i: (LINES[i].column, LINES[i].baseline)))


def _rasterize(destination: pymupdf.Page, source: pymupdf.Page, clip: pymupdf.Rect) -> None:
    pixels = source.get_pixmap(dpi=SCAN_DPI, clip=clip, alpha=False)
    destination.insert_image(clip, pixmap=pixels)


def _table(page: pymupdf.Page) -> None:
    box = TABLE_BOX
    row_h = (box.y1 - box.y0) / len(TABLE)
    col_w = (box.x1 - box.x0) / len(TABLE[0])
    for row_index, row in enumerate(TABLE):
        y = box.y0 + row_index * row_h
        for col_index, value in enumerate(row):
            x = box.x0 + col_index * col_w
            page.draw_rect(pymupdf.Rect(x, y, x + col_w, y + row_h), width=0.6)
            page.insert_text((x + 8, y + 20), value, fontsize=12)


def _draw_columns(page: pymupdf.Page, columns: set[str]) -> None:
    for line in LINES:
        if line.column in columns:
            page.insert_text((line.x, line.baseline), line.text, fontsize=12)


def write_controls(directory: Path) -> dict[str, Path]:
    """Generate controls whose visible words match and whose PDF encodings differ."""
    directory.mkdir(parents=True, exist_ok=True)
    paths = {name: directory / f"{name}.pdf" for name in FORMS}
    with pymupdf.open() as native, pymupdf.open() as raster, pymupdf.open() as mixed:
        page = native.new_page(width=WIDTH_PT, height=HEIGHT_PT)
        _draw_columns(page, {"left", "right"})
        _table(page)
        _rasterize(raster.new_page(width=WIDTH_PT, height=HEIGHT_PT), page, page.rect)
        hybrid = mixed.new_page(width=WIDTH_PT, height=HEIGHT_PT)
        _draw_columns(hybrid, {"left"})
        for clip in (MIXED_RASTER_BOX, MIXED_TABLE_BOX):
            _rasterize(hybrid, page, pymupdf.Rect(clip))
        for doc, path in zip((native, raster, mixed), paths.values(), strict=True):
            doc.save(path, deflate=True, no_new_id=True)
    return paths
