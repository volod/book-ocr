"""The page labels a reader sees: the book's own page first, the PDF page beside it.

A page keeps its PDF page as its identity: the `^pNNNN` anchor and the `#page=` link. The printed
folio labels a page, and file names carry it beside the PDF page, but it cannot name a page alone:
a scan can hold a run of pages twice and leaves pages unnumbered.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from book_ocr.contracts.structure import DocumentStructure

FRONT_MATTER_LABEL = "front matter"
UNNUMBERED_LABEL = "unnumbered"
# The same three kinds of page in a file name: `p52`, `fm3`, `un`.
_PRINTED_TOKEN = "p"
_FRONT_TOKEN = "fm"
_UNNUMBERED_TOKEN = "un"
_NOT_TOKEN = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True, slots=True)
class PageLabels:
    """PDF page to its reader-facing label. A page the structure never saw is `PDF N`."""

    folios: Mapping[int, str] = field(default_factory=dict)
    # Pages whose folio is a printed number, keyed to the numbering scheme that printed it.
    schemes: Mapping[int, str] = field(default_factory=dict)
    # The file-name form of each folio: `p52`, `pv`, `fm3`, `un`.
    tokens: Mapping[int, str] = field(default_factory=dict)

    def folio(self, pdf_page: int) -> str | None:
        """`p. 52`, `p. v`, `front matter 3`, `unnumbered`; None for an unknown page."""
        return self.folios.get(pdf_page)

    def page(self, pdf_page: int) -> str:
        """`p. 52 (PDF 69)`."""
        return self.span(pdf_page, pdf_page)

    def span(self, start: int, end: int) -> str:
        """`pp. 52-53 (PDF 69-70)`, or `front matter 1 to p. vi (PDF 1-7)` across schemes."""
        pdf = f"PDF {start}" if start == end else f"PDF {start}-{end}"
        first, last = self.folio(start), self.folio(end)
        if first is None or last is None:
            return pdf
        if start == end or first == last:
            return f"{first} ({pdf})"
        scheme = self.schemes.get(start)
        if scheme is not None and scheme == self.schemes.get(end):
            return f"pp. {first.removeprefix('p. ')}-{last.removeprefix('p. ')} ({pdf})"
        return f"{first} to {last} ({pdf})"

    def token(self, pdf_page: int) -> str:
        """`p52`, `pv`, `fm3`, `un`; empty for an unknown page."""
        return self.tokens.get(pdf_page, "")

    def token_span(self, start: int, end: int) -> str:
        """`p500-503`, `pv-vi`, `fm1-pvi` across schemes; empty when either end is unknown."""
        first, last = self.token(start), self.token(end)
        if not first or not last:
            return ""
        if first == last:
            return first
        scheme = self.schemes.get(start)
        if scheme is not None and scheme == self.schemes.get(end):
            return f"{first}-{last.removeprefix(_PRINTED_TOKEN)}"
        return f"{first}-{last}"


def page_labels(structure: DocumentStructure) -> PageLabels:
    """Labels for every page the structure numbered, counted front matter included."""
    folios: dict[int, str] = {}
    schemes: dict[int, str] = {}
    tokens: dict[int, str] = {}
    front = 0
    for page in structure.pages:
        number = page.pdf_page
        if page.printed and page.scheme != "none":
            folios[number] = f"p. {page.printed}"
            schemes[number] = page.scheme
            folio = _NOT_TOKEN.sub("-", page.printed.lower()).strip("-")
            tokens[number] = _PRINTED_TOKEN + folio if folio else _UNNUMBERED_TOKEN
        elif page.status == "front-matter":
            front += 1
            folios[number] = f"{FRONT_MATTER_LABEL} {front}"
            tokens[number] = f"{_FRONT_TOKEN}{front}"
        else:
            folios[number] = UNNUMBERED_LABEL
            tokens[number] = _UNNUMBERED_TOKEN
    return PageLabels(folios, schemes, tokens)
