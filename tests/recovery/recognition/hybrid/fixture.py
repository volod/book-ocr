"""Ground truth for mixed, rotated and blank pages without third-party page content."""

from pathlib import Path

import cv2
import numpy as np
import pymupdf

from book_ocr.recovery.preprocess.images import encode_png

NATIVE_BODY = "The blue channel reads 42."
RASTER_BODY = "The spare channel stays open."
WRONG_LAYER = "The blue channel reads 99."
STALE_LAYER = "The stale channel stays lost."
VISIBLE_READING = "The spare channel stays open."
NATIVE_IMAGE = (70, 245, 230, 345)
VECTOR = (310, 250, 470, 345)
SCAN_FIGURE = (100, 180, 260, 280)
COMPOSITE = (70, 440, 230, 540)
CAPTIONS = (
    "Figure 1-1 Native image",
    "Figure 1-2 Vector image",
    "Figure 1-3 Composite image",
    "Figure 2-1 Scanned image",
)
PAGE_SIZE = (550, 700)
DPI = 144


def write_hybrid(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as doc, pymupdf.open() as sheets:
        _mixed(doc, sheets)
        _scan(doc, sheets)
        _rotated(doc)
        blank = doc.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
        blank.insert_text((70, 90), "Invisible page noise", render_mode=3)
        doc.save(path, deflate=True, no_new_id=True)
    return path


def _mixed(doc: pymupdf.Document, sheets: pymupdf.Document) -> None:
    page = doc.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
    sheet = sheets.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
    sheet.insert_text((310, 165), RASTER_BODY, fontsize=13)
    strip = pymupdf.Rect(293, 143, 525, 180)
    paper = sheet.get_pixmap(dpi=DPI, clip=strip)
    page.insert_text((310, 165), STALE_LAYER, fontsize=13)
    page.insert_image(strip, pixmap=paper)
    beneath = pymupdf.Rect(60, 52, 280, 112)
    page.draw_rect(beneath, color=None, fill=(0.94, 0.94, 0.94))
    page.insert_text((70, 90), NATIVE_BODY, fontsize=15)
    page.insert_text((70, 90), WRONG_LAYER, fontsize=15, render_mode=3)
    xref = page.insert_image(pymupdf.Rect(NATIVE_IMAGE), stream=_diagram_png())
    page.insert_image(pymupdf.Rect(COMPOSITE), xref=xref)
    page.draw_line((85, 470), (205, 511), color=(0.9, 0, 0), width=3)
    _diagram(page, VECTOR)
    _caption(page, NATIVE_IMAGE, CAPTIONS[0])
    _caption(page, VECTOR, CAPTIONS[1])
    _caption(page, COMPOSITE, CAPTIONS[2])


def _scan(doc: pymupdf.Document, sheets: pymupdf.Document) -> None:
    sheet = sheets.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
    sheet.insert_text((70, 85), "A scanned page keeps its drawing.", fontsize=14)
    _diagram(sheet, SCAN_FIGURE)
    _caption(sheet, SCAN_FIGURE, CAPTIONS[3])
    page = doc.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
    page.insert_image(page.rect, pixmap=sheet.get_pixmap(dpi=DPI))


def _rotated(doc: pymupdf.Document) -> None:
    page = doc.new_page(width=550, height=700)
    page.insert_text((95, 490), "Rotated PDF caption control.", fontsize=16, rotate=90)
    _diagram(page, (165, 180, 295, 280))
    page.insert_text((315, 274), "Figure 3-1 Rotated layout", fontsize=12, rotate=90)
    page.set_cropbox(pymupdf.Rect(30, 40, 520, 650))
    page.set_rotation(90)


def _caption(page: pymupdf.Page, rect: tuple[int, int, int, int], text: str) -> None:
    page.insert_text((rect[0] + 6, rect[3] + 21), text, fontsize=12)


def _diagram(page: pymupdf.Page, rect: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = rect
    page.draw_rect(pymupdf.Rect(rect), color=(0.08, 0.35, 0.6), width=2)
    page.draw_polyline(
        [(x0, y1), (x0 + 40, y0 + 45), (x1 - 40, y1 - 30), (x1, y0)],
        color=(0, 0.4, 0.32),
        width=3,
    )


def _diagram_png() -> bytes:
    image = np.full((200, 320, 3), 255, np.uint8)
    cv2.rectangle(image, (3, 3), (316, 196), (15, 80, 150), 7)
    cv2.line(image, (4, 194), (311, 8), (60, 150, 40), 12)
    return encode_png(image)
