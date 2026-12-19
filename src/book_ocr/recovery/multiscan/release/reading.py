"""Page-indexed reading text and invisible Unicode search over the selected scans."""

import html
import json
import math
import re
import textwrap
from pathlib import Path

import pymupdf

from book_ocr.contracts.structure import StructureNode
from book_ocr.recovery.multiscan.constants import CONTENT_KINDS
from book_ocr.recovery.publication.vault.types import BookLoad, RenderBlock


def parts(block: RenderBlock) -> list[str]:
    caption = "" if "<caption>" in block.text.lower() else block.caption
    return [s for s in (caption, block.text) if s.strip()]


def plain(text: str) -> str:
    """Remove table markup only. Keep comparison signs in math and text."""
    if "<table" not in text.lower():
        return text
    text = re.sub(r"</(?:td|th)>", "\t", text, flags=re.I)
    text = re.sub(r"</(?:tr|caption)>|<br\s*/?>", "\n", text, flags=re.I)
    return html.unescape(re.sub(r"</?[a-z][^>]*>", "", text, flags=re.I)).strip()


def angle(directory: Path) -> int:
    path = directory / "layout/stage.json"
    return int(json.loads(path.read_bytes())["meta"].get("upright_deg", 0)) if path.exists() else 0


def reading_text(book: BookLoad, blocks: dict[int, list[RenderBlock]]) -> bytes:
    pages = []
    for page in book.structure.pages:
        items = [
            plain(t) for b in blocks[page.pdf_page] if b.kind in CONTENT_KINDS for t in parts(b)
        ]
        heading = f"--- PDF {page.pdf_page} | Printed {page.printed or '-'} ---"
        pages.append("\n\n".join([heading, *items]))
    return ("\n\n".join(pages) + "\n").encode()


_LINE_SPACING = 1.3
_WIDTH_FACTOR = 2.5


def _overlay(page: pymupdf.Page, font: pymupdf.Font, blocks: list[RenderBlock], turn: int) -> None:
    page.insert_font(fontname="RecoveryOCR", fontbuffer=font.buffer)
    shape = page.new_shape()
    for block in blocks:
        region = block.region
        text = " ".join(" ".join(plain(s) for s in parts(block)).split())
        if not region or not text:
            continue
        sx, sy = page.rect.width / region.width, page.rect.height / region.height
        x, y = region.x0 * sx, region.y0 * sy
        w, h = region.x1 * sx - x, region.y1 * sy - y
        if min(w, h) <= 0:
            continue
        lines = textwrap.wrap(text, max(1, math.ceil(math.sqrt(len(text) * w * _WIDTH_FACTOR / h))))
        width = max(font.text_length(line) for line in lines)
        size = min(h / ((_LINE_SPACING + 0.2) * len(lines)), w / max(width, 1))
        point = (x + w, y + h - size) if turn == 180 else (x, y + size)
        shape.insert_text(
            point,
            lines,
            fontsize=size,
            fontname="RecoveryOCR",
            lineheight=_LINE_SPACING,
            rotate=180 if turn == 180 else 0,
            render_mode=3,
        )
    shape.commit()


def _outline(node: StructureNode, level: int = 1) -> list[list[int | str]]:
    title = " ".join(s for s in (node.number, node.title) if s) or node.node_id
    items: list[list[int | str]] = [[level, title, node.pdf_start]]
    for child in node.children:
        items.extend(_outline(child, level + 1))
    return items


def searchable(
    book: BookLoad, blocks: dict[int, list[RenderBlock]], run: Path, target: Path
) -> int:
    """Keep the merged scan visible. Add a searchable layer with approximate positions."""
    font = pymupdf.Font("cjk")
    with pymupdf.open(book.pdf) as pdf:
        labels = []
        for page, row in zip(pdf, book.structure.pages, strict=True):
            turn = angle(run / "pages" / row.page_id)
            rotation = page.rotation
            page.set_rotation(0)
            _overlay(page, font, blocks[row.pdf_page], turn)
            page.set_rotation((rotation + turn) % 360)
            labels.append(
                {"startpage": row.pdf_page - 1, "prefix": row.printed or f"PDF-{row.pdf_page}"}
            )
        pdf.set_page_labels(labels)
        pdf.set_toc(_outline(book.structure.hierarchy))
        pdf.save(target, deflate=True, garbage=3)
    with pymupdf.open(target) as check:
        return sum(bool(page.get_text().strip()) for page in check)
