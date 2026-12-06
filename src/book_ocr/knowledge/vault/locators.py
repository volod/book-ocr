"""Where a concept note's index locator takes its reader.

A locator whose printed page exactly one page of the scan carries links that page's vault anchor,
the passage itself, with the PDF page beside it; a fitted folio says so. A printed page the scan
lacks or holds twice keeps no PDF page and is worded as the scan condition words it: not in the
scan, or held twice, with a link to each copy.
"""

from collections.abc import Callable

from book_ocr.knowledge.core.contracts.ontology import IndexLocator
from book_ocr.knowledge.ontology.source import PageMap
from book_ocr.recovery.document.structure.folios.page_labels import PageLabels
from book_ocr.recovery.publication.projection.locations import PageTarget

PageHref = Callable[[int], str]
FITTED_WORDS = "folio fitted"
MISSING_WORDS = "not in the scan"
UNMAPPED_WORDS = "unmapped"
_TIMES = {2: "twice"}


def locator_place(
    locator: IndexLocator, pages: PageMap, labels: PageLabels, page_href: PageHref, up: str
) -> str:
    """The words and links after `index cites p. N, ` on a note ``up`` below the vault root."""
    if locator.pdf_page is not None:
        place = _opened(locator.pdf_page, pages, labels, page_href, up)
        return f"{place}, {FITTED_WORDS}" if locator.fitted else place
    holders = pages.holders.get(locator.printed, ())
    if not holders:
        return MISSING_WORDS
    if len(holders) == 1:
        return UNMAPPED_WORDS
    times = _TIMES.get(len(holders), f"{len(holders)} times")
    copies = ", ".join(_page_link(pdf, pages, labels, page_href, up) for pdf in holders)
    return f"the scan holds p. {locator.printed} {times}: {copies}"


def _opened(pdf_page: int, pages: PageMap, labels: PageLabels, page_href: PageHref, up: str) -> str:
    target = pages.by_pdf.get(pdf_page)
    pdf = f"[PDF {pdf_page}]({page_href(pdf_page)})"
    if target is None:
        return f"[{labels.page(pdf_page)}]({page_href(pdf_page)})"
    return f"{_vault_link(target, labels, up)} ({pdf})"


def _page_link(
    pdf_page: int, pages: PageMap, labels: PageLabels, page_href: PageHref, up: str
) -> str:
    target = pages.by_pdf.get(pdf_page)
    if target is None:
        return f"[{labels.page(pdf_page)}]({page_href(pdf_page)})"
    return _vault_link(target, labels, up)


def _vault_link(target: PageTarget, labels: PageLabels, up: str) -> str:
    return f"[{labels.page(target.pdf_page)}]({up}{target.vault_file}#^{target.vault_anchor})"
