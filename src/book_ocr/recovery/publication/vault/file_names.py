"""One pattern for every name a reader browses in the vault.

A reader finds a passage by chapter, section, and printed page, so each name says those first
and keeps the PDF page beside them::

    content/<serial>_<division>[_<number>]_<title>_<book pages>_pdf<pdf pages>.md
        0659_ch17_17-1-1_electro-optical-observation-payloads_p500-503_pdf551-554.md
        0001_front_fm1-pvi_pdf1-7.md
    source/pages/pdf0552_p501.png
    review/pdf0795_p778_b0012_formula.png
    assets/ch17_observation-payloads/pdf0552_p501_0003_figure_17-5.png

The division is the part of the book: `front` before the first chapter, `chNN` for a numbered
chapter, `app-x` for a lettered appendix, the title of an unnumbered one (`preface`,
`references`, `index`), and `book` for untitled pages after the first chapter. Book pages are
`p52`, `pv`, `fm3` (front matter without a folio), or `un` (unnumbered). The serial keeps names
in reading order and unique; the PDF page keeps them apart where the scan repeats folios.
"""

from dataclasses import dataclass, field

from book_ocr.contracts.structure import DocumentStructure, StructureNode
from book_ocr.recovery.document.structure.folios.page_labels import PageLabels, page_labels
from book_ocr.recovery.publication.vault.constants import FILE_INDEX_WIDTH
from book_ocr.recovery.publication.vault.names import ascii_slug, parents_of

FRONT_DIVISION = "front"
BOOK_DIVISION = "book"
TITLE_LIMIT = 48
_CHAPTER_WIDTH = 2


@dataclass(frozen=True, slots=True)
class VaultNames:
    """File names for one vault, from its structure and page labels."""

    labels: PageLabels = field(default_factory=PageLabels)
    # Node id to the chapter-level node it sits in; the root maps to itself.
    tops: dict[str, StructureNode] = field(default_factory=dict)
    # The PDF page the first chapter-level node starts on; pages before it are front matter.
    first_chapter: int = 0

    def division(self, node: StructureNode, pdf_start: int | None = None) -> str:
        """`front`, `book`, `ch17`, `app-c`, or an unnumbered chapter's title.

        Untitled book pages are `front` when they start before the first chapter.
        """
        top = self.tops.get(node.node_id, node)
        if top.level == "book":
            start = node.pdf_start if pdf_start is None else pdf_start
            return FRONT_DIVISION if start < self.first_chapter else BOOK_DIVISION
        number = top.number.strip()
        if number.isdigit():
            return f"ch{int(number):0{_CHAPTER_WIDTH}d}"
        if len(number) == 1 and number.isalpha():
            return f"app-{number.lower()}"
        if number:
            return f"ch-{ascii_slug(number)}"
        return ascii_slug(top.title, TITLE_LIMIT) or top.level

    def note(self, serial: int, node: StructureNode, pdf_start: int, pdf_end: int) -> str:
        """The content note's stem, without `.md`."""
        top = self.tops.get(node.node_id, node)
        parts = [f"{serial:0{FILE_INDEX_WIDTH}d}", self.division(node, pdf_start)]
        if node is not top and node.level != "book":
            number = ascii_slug(node.number)
            title = ascii_slug(node.title, TITLE_LIMIT)
            parts.extend(part for part in (number, title) if part)
        elif top.level == "chapter" and top.number.strip():
            parts.append(ascii_slug(top.title, TITLE_LIMIT))
        parts.extend((self._book_pages(pdf_start, pdf_end), _pdf_pages(pdf_start, pdf_end)))
        return "_".join(part for part in parts if part)

    def asset_folder(self, node: StructureNode, pdf_page: int | None = None) -> str:
        """`ch17_observation-payloads`, `references`, `front`: one folder per chapter."""
        top = self.tops.get(node.node_id, node)
        division = self.division(node, pdf_page)
        if top.level == "chapter" and top.number.strip():
            title = ascii_slug(top.title, TITLE_LIMIT)
            return f"{division}_{title}" if title else division
        return division

    def page_stem(self, pdf_page: int, page_id: str) -> str:
        """`pdf0552_p501`: the padded PDF page, then the book page."""
        pdf = f"pdf{page_id.removeprefix('p')}"
        token = self.labels.token(pdf_page)
        return f"{pdf}_{token}" if token else pdf

    def page_image(self, pdf_page: int, page_id: str) -> str:
        """`source/pages/` file name of one rendered scan."""
        return f"{self.page_stem(pdf_page, page_id)}.png"

    def crop(self, pdf_page: int, page_id: str, block_id: str, kind: str) -> str:
        """`review/pdf0795_p778_b0012_formula.png`: a formula or table scan crop."""
        block = block_id.removeprefix(f"{page_id}-")
        return f"review/{self.page_stem(pdf_page, page_id)}_{block}_{ascii_slug(kind)}.png"

    def _book_pages(self, start: int, end: int) -> str:
        return self.labels.token_span(start, end)


def vault_names(structure: DocumentStructure) -> VaultNames:
    """Names for the vault of one structure."""
    parents = parents_of(structure.hierarchy)
    root = structure.hierarchy
    tops: dict[str, StructureNode] = {root.node_id: root}
    for node_id, parent in parents.items():
        if parent is None:
            continue
        top = _top(node_id, parents)
        if top is not None:
            tops[node_id] = top
    chapters = [child.pdf_start for child in root.children]
    first = min(chapters) if chapters else root.pdf_end + 1
    return VaultNames(page_labels(structure), tops, first)


def _top(node_id: str, parents: dict[str, StructureNode | None]) -> StructureNode | None:
    """The ancestor that is a child of the root, or the node itself when it is one."""
    chain: list[StructureNode] = []
    current = parents.get(node_id)
    while current is not None:
        chain.append(current)
        current = parents.get(current.node_id)
    # chain ends at the root; the top is the node just below it.
    if len(chain) >= 2:
        return chain[-2]
    return None


def _pdf_pages(start: int, end: int) -> str:
    return f"pdf{start}" if start == end else f"pdf{start}-{end}"
