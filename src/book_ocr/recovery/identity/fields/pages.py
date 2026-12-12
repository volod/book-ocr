"""The pages bibliographic fields are read from: the front matter and the back cover.

The front matter is every page before the first arabic page the structure read, capped at
FRONT_LIMIT pages; the contents pages are among them. The last BACK_PAGES PDF pages may hold a
back cover with an ISBN barcode.
"""

from dataclasses import dataclass

from book_ocr.contracts.identity import Evidence
from book_ocr.recovery.publication.vault.types import BookLoad, RenderBlock

FRONT_LIMIT = 40
BACK_PAGES = 4
_SKIPPED_KINDS = frozenset(
    {"page-number", "ornament", "neighbour-page-bleed", "formula", "table", "running-header"}
)


@dataclass(frozen=True, slots=True)
class FieldPage:
    """One candidate page: its readable blocks in reading order and their joined text."""

    pdf_page: int
    blocks: tuple[RenderBlock, ...]
    front: bool

    @property
    def text(self) -> str:
        return "\n".join(block.text for block in self.blocks)

    @property
    def word_count(self) -> int:
        return len(self.text.split())

    def evidence(self, quote: str, block: RenderBlock | None = None) -> Evidence:
        """Evidence for a quote on this page, naming the block that holds it."""
        holder = block or next((b for b in self.blocks if quote and quote in b.text), None)
        return Evidence(
            pdf_page=self.pdf_page,
            block_id=holder.block_id if holder is not None else None,
            quote=quote,
        )


def candidate_pages(loaded: BookLoad) -> tuple[set[int], set[int]]:
    """The PDF pages fields are read from, whatever text they hold: front matter and back."""
    pages = loaded.structure.pages
    contents_end = max(loaded.structure.contents_pages, default=0)
    front: set[int] = set()
    for page in pages:
        if page.pdf_page > FRONT_LIMIT:
            break
        if (
            page.pdf_page > contents_end
            and page.scheme == "arabic"
            and page.status in ("observed", "gap")
        ):
            break
        front.add(page.pdf_page)
    back_start = loaded.config.source.page_count - BACK_PAGES + 1
    return front, {page.pdf_page for page in pages if page.pdf_page >= back_start}


def field_pages(loaded: BookLoad) -> list[FieldPage]:
    """The front-matter, contents, and back-cover pages, in PDF order, with readable text."""
    front, back = candidate_pages(loaded)
    by_page: dict[int, list[RenderBlock]] = {}
    for block in loaded.blocks:
        if block.pdf_page in front | back and _readable(block):
            by_page.setdefault(block.pdf_page, []).append(block)
    return [
        FieldPage(page, tuple(blocks), page in front) for page, blocks in sorted(by_page.items())
    ]


def _readable(block: RenderBlock) -> bool:
    return (
        block.kind not in _SKIPPED_KINDS
        and not block.failed
        and block.resolved is not None
        and bool(block.text.strip())
    )
