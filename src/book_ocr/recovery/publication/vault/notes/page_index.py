"""The page index: each book page, the PDF page it is on, the note that holds it, and its scan.

A reader holding the printed book looks a page up by its printed number. The index lists every
PDF page in order with that number first, so a repeated folio shows up as two rows with different
PDF pages, and an unnumbered page keeps its place between its neighbours.
"""

from book_ocr.recovery.document.structure.folios.page_labels import PageLabels
from book_ocr.recovery.publication.vault.constants import (
    CONTENT_DIRNAME,
    SOURCE_DIRNAME,
    SOURCE_PAGES_DIRNAME,
    TOC_FILENAME,
)
from book_ocr.recovery.publication.vault.defects.notes import (
    PageLink,
    printed_pages,
    short,
    summary_lines,
)
from book_ocr.recovery.publication.vault.defects.types import defects_at, within
from book_ocr.recovery.publication.vault.file_names import FRONT_DIVISION
from book_ocr.recovery.publication.vault.names import node_label
from book_ocr.recovery.publication.vault.types import RenderContext, VaultFile

PAGE_INDEX_FILENAME = "05_Pages.md"
PAGE_INDEX_TITLE = "Pages"
CONDITION_HEADING = "Scan condition"


Holders = dict[int, tuple[VaultFile, str]]


def page_holders(files: list[VaultFile]) -> Holders:
    """PDF page to the first note that holds it and that page's anchor there."""
    holder: Holders = {}
    for file in files:
        for pdf_page, anchor in file.page_anchors.items():
            holder.setdefault(pdf_page, (file, anchor))
    return holder


def page_link(holders: Holders, labels: PageLabels, prefix: str) -> PageLink:
    """A link that opens a PDF page where the vault holds it, from a note `prefix` away."""

    def link(pdf_page: int) -> str:
        held = holders.get(pdf_page)
        if held is None:
            return labels.page(pdf_page)
        file, anchor = held
        return f"[{labels.page(pdf_page)}]({prefix}{file.stem}.md#^{anchor})"

    return link


def render_page_index(holders: Holders, ctx: RenderContext, pages: list[tuple[int, str]]) -> str:
    """Markdown for `05_Pages.md`. ``pages`` is every (PDF page, page id) of the book."""
    link = page_link(holders, ctx.labels, f"{CONTENT_DIRNAME}/")
    summary = summary_lines(ctx.defects, ctx.labels, link)
    head = [
        "| Book page | PDF page | Note | Scan | Scan condition |",
        "| --- | --- | --- | --- | --- |",
    ]
    rows: list[str] = []
    for pdf_page, page_id in pages:
        rows.extend(_gap_rows(pdf_page, ctx))
        rows.append(_row(pdf_page, page_id, holders.get(pdf_page), ctx))
    intro = (
        "Each page in reading order: the book's own page number, the PDF page it is on, "
        "the note that holds it, its scan, and what is wrong with the scan there. A printed "
        "number can appear twice when the scan repeats pages; the PDF page tells them apart."
    )
    lines = [
        f"[Contents]({TOC_FILENAME})",
        "",
        f"# {PAGE_INDEX_TITLE}",
        "",
        intro,
        "",
        f"## {CONDITION_HEADING}",
        "",
        *([f"- {line}" for line in summary] or ["No defect was found in the scan."]),
        "",
        "## Page map",
        "",
        *head,
        *rows,
    ]
    return "\n".join(lines) + "\n"


def _gap_rows(pdf_page: int, ctx: RenderContext) -> list[str]:
    """A row for printed pages the scan lacks, just before the page that follows them."""
    rows: list[str] = []
    here = defects_at(ctx.defects, pdf_page)
    for item in here:
        printed = printed_pages(item)
        if item.kind == "skipped-numbers":
            rows.append(
                f"| {printed} | - | numbers skipped in print; the text runs on | - "
                "| skipped numbers |"
            )
        if item.kind != "missing-pages":
            continue
        chapters = [
            f"chapter {other.title}"
            for other in here
            if other.kind == "missing-chapter" and within(other.printed_first or 0, item)
        ]
        held = f"; holds {', '.join(chapters)}" if chapters else ""
        rows.append(f"| {printed} | - | not in the scan{_cell(held)} | - | missing |")
    return rows


def _row(
    pdf_page: int, page_id: str, held: tuple[VaultFile, str] | None, ctx: RenderContext
) -> str:
    folio = ctx.labels.folio(pdf_page) or "-"
    if held is None:
        note = "-"
    else:
        file, anchor = held
        label = _cell(_note_title(file, ctx))
        note = f"[{label}]({CONTENT_DIRNAME}/{file.stem}.md#^{anchor})"
    scan = "-"
    if ctx.fallback and pdf_page in ctx.pages_with_images:
        name = ctx.names.page_image(pdf_page, page_id)
        scan = f"[scan]({SOURCE_DIRNAME}/{SOURCE_PAGES_DIRNAME}/{name})"
    condition = "; ".join(
        short(item)
        for item in defects_at(ctx.defects, pdf_page)
        if item.kind not in {"missing-pages", "missing-chapter", "skipped-numbers"}
    )
    return f"| {folio} | {pdf_page} | {note} | {scan} | {_cell(condition) or '-'} |"


def _note_title(file: VaultFile, ctx: RenderContext) -> str:
    if file.node.level != "book":
        return node_label(file.node)
    front = ctx.names.division(file.node, file.pdf_start) == FRONT_DIVISION
    return "Front matter" if front else "Untitled pages"


def _cell(text: str) -> str:
    """Text that cannot end a table cell or open a link."""
    return text.replace("|", "\\|").replace("[", "(").replace("]", ")")
