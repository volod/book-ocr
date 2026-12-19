"""What one recovered scan says about each of its pages, read once for the comparison.

Each page carries its printed key, its content words, whether recovery failed, its coverage, the
uncertain spans the quality manifest lists for it, and the scan defects the vault detectors found
on it. A page the scan holds twice names its first copy. Nothing here is a confidence: every
reading is a count or a fact the run already recorded.
"""

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from book_ocr.contracts.run import BookOcrRunConfig
from book_ocr.contracts.scan_condition import ScanDefect
from book_ocr.contracts.structure import PrintedPage
from book_ocr.recovery.document.structure.text import roman_value
from book_ocr.recovery.multiscan.constants import CONTENT_KINDS, PAGE_DEFECTS
from book_ocr.recovery.publication.vault.defects.scan_defects import scan_defects
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.publication.vault.types import BookLoad, RenderBlock
from book_ocr.recovery.review.io import manifest_path, queue_path, read_manifest, read_queue

_WORD = re.compile(r"[a-z0-9]+")
# Sort rank of a printed series: unnumbered front pages, then roman, then arabic.
SERIES_RANK = {"roman": 1, "arabic": 2}


@dataclass(frozen=True, slots=True)
class PageProfile:
    """One PDF page of one scan."""

    pdf_page: int
    printed: str | None
    scheme: str
    # (series rank, value) of a printed number this page carries, else None.
    number: tuple[int, int] | None
    # True when the folio was read on the page, False when the structure fitted it.
    observed: bool
    tokens: tuple[str, ...]
    # The page's content text in reading order, blocks separated by blank lines.
    text: str
    failed: bool
    coverage: str
    uncertain: int
    defects: tuple[str, ...]
    copy_of: int | None

    @property
    def key(self) -> str | None:
        return None if self.number is None else f"{self.scheme}:{self.printed}"

    @property
    def words(self) -> int:
        return len(self.tokens)


@dataclass(frozen=True, slots=True)
class ScanProfile:
    """One input scan: its run, its label, and its pages in PDF order."""

    run_dir: Path
    label: str
    config: BookOcrRunConfig
    pages: tuple[PageProfile, ...]
    open_review_items: int


class _TableText(HTMLParser):
    """Read text nodes without turning markup or embedded images into words."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def profile_scan(run_dir: Path, label: str, loaded: BookLoad | None = None) -> ScanProfile:
    """Read one run's structure, ledger, defects, and quality manifest into page profiles.

    ``loaded`` is the run as `load_book` reads it, when the caller already holds it.
    """
    loaded = loaded or load_book(run_dir)
    defects = scan_defects(loaded)
    content = _content_blocks(loaded.blocks)
    failed = {block.pdf_page for block in loaded.blocks if block.failed}
    coverage, uncertain = _quality(run_dir, loaded.blocks)
    copies = {row.pdf_page: row.other_pdf_page for row in defects if row.kind == "duplicate"}
    on_page = _page_defects(defects)
    pages = tuple(
        _page(
            printed,
            content.get(printed.pdf_page, []),
            printed.pdf_page in failed,
            coverage.get(printed.pdf_page, "failed" if printed.pdf_page in failed else "read"),
            uncertain.get(printed.pdf_page, 0),
            on_page.get(printed.pdf_page, ()),
            copies.get(printed.pdf_page),
        )
        for printed in loaded.structure.pages
    )
    queue = queue_path(run_dir)
    open_items = len(read_queue(queue).work_items()) if queue.is_file() else 0
    return ScanProfile(run_dir, label, loaded.config, pages, open_items)


def _page(
    printed: PrintedPage,
    blocks: list[RenderBlock],
    failed: bool,
    coverage: str,
    uncertain: int,
    defects: tuple[str, ...],
    copy_of: int | None,
) -> PageProfile:
    return PageProfile(
        pdf_page=printed.pdf_page,
        printed=printed.printed,
        scheme=printed.scheme,
        number=printed_number(printed.printed, printed.scheme),
        observed=printed.status == "observed",
        tokens=tuple(token for block in blocks for token in _words(block)),
        text="\n\n".join(
            value.strip()
            for block in blocks
            for value in ("" if "<caption>" in block.text.lower() else block.caption, block.text)
            if value.strip()
        ),
        failed=failed,
        coverage=coverage,
        uncertain=uncertain,
        defects=defects,
        copy_of=copy_of,
    )


def printed_number(printed: str | None, scheme: str) -> tuple[int, int] | None:
    """(series rank, value) of a printed label, or None when it names no number."""
    if printed is None or scheme not in SERIES_RANK:
        return None
    value = roman_value(printed) if scheme == "roman" else _arabic(printed)
    return None if value is None else (SERIES_RANK[scheme], value)


def _arabic(text: str) -> int | None:
    return int(text) if text.isdigit() else None


def _content_blocks(blocks: list[RenderBlock]) -> dict[int, list[RenderBlock]]:
    parts: dict[int, list[RenderBlock]] = {}
    for block in blocks:
        if block.failed or block.kind not in CONTENT_KINDS or not block.text.strip():
            continue
        parts.setdefault(block.pdf_page, []).append(block)
    return parts


def _words(block: RenderBlock) -> list[str]:
    text = block.text
    if block.kind == "table" and "<table" in text.lower():
        parser = _TableText()
        parser.feed(text)
        parser.close()
        text = " ".join(parser.parts)
    return _WORD.findall(text.lower())


def _quality(run_dir: Path, blocks: list[RenderBlock]) -> tuple[dict[int, str], dict[int, int]]:
    """Coverage and uncertain-span count per page: the quality manifest, else the span marks."""
    path = manifest_path(run_dir)
    if path.is_file():
        manifest = read_manifest(path)
        coverage: dict[int, str] = {page.pdf_page: page.coverage for page in manifest.pages}
        return coverage, {page.pdf_page: len(page.rows) for page in manifest.pages}
    uncertain: dict[int, int] = {}
    for block in blocks:
        uncertain[block.pdf_page] = uncertain.get(block.pdf_page, 0) + len(block.marks)
    return {}, uncertain


def _page_defects(defects: list[ScanDefect]) -> dict[int, tuple[str, ...]]:
    found: dict[int, list[str]] = {}
    for row in defects:
        if row.kind in PAGE_DEFECTS and row.kind not in found.get(row.pdf_page, []):
            found.setdefault(row.pdf_page, []).append(row.kind)
    return {page: tuple(kinds) for page, kinds in found.items()}
