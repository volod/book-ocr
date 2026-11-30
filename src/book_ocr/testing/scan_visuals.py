"""An image-only index page with known text omissions and a drawing."""

from pathlib import Path

import pymupdf

DPI = 144
READ_LINE = "Recovered heading"
CAPTION = "Figure 1-1 Tracking diagram"
ENTRY = (40, 130, 285, 145)
ENTRY_FOLIO = (247, 131, 268, 147)
LEADERS = (50, 157, 195, 174)
SHORT_LINE = (64, 214, 160, 229)
DRAWING = (115, 310, 375, 455)
BLEED = (486, 175, 510, 383)


def write_scan_visuals(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as source, pymupdf.open() as raster:
        sheet = source.new_page(width=510, height=570)
        sheet.insert_text((42, 60), READ_LINE, fontsize=14)
        sheet.insert_text((ENTRY[0], ENTRY[3]), "Uncovered index entry ......... 42", fontsize=16)
        sheet.insert_text((LEADERS[0], LEADERS[3]), "." * 49, fontsize=10)
        sheet.insert_text((SHORT_LINE[0], SHORT_LINE[3]), "Missed word", fontsize=12)
        left, top, right, bottom = DRAWING
        sheet.draw_rect(pymupdf.Rect(DRAWING), width=2)
        sheet.draw_polyline([(left, bottom), (205, 389), (260, 413), (right, top)], width=3)
        sheet.insert_text((118, 480), CAPTION, fontsize=14)
        left, top, right, bottom = BLEED
        sheet.draw_rect(pymupdf.Rect(left, top, right + 2, bottom), width=2)
        for y in range(top + 16, bottom, 16):
            sheet.insert_text((left + 4, y), "Clipped", fontsize=12)
        page = raster.new_page(width=sheet.rect.width, height=sheet.rect.height)
        page.insert_image(page.rect, pixmap=sheet.get_pixmap(dpi=DPI))
        raster.save(path, deflate=True, no_new_id=True)
    return path
