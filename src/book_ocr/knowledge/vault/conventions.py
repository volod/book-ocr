"""book-ocr's side of the core's vault port: its note names and the links to its pages."""

from dataclasses import dataclass

from book_ocr.contracts.markers import MARKER
from book_ocr.knowledge.core.contracts.ontology import IndexLocator
from book_ocr.knowledge.ontology.source import PageMap
from book_ocr.knowledge.vault.locators import PageHref, locator_place
from book_ocr.recovery.document.structure.folios.page_labels import PageLabels
from book_ocr.recovery.publication.vault.constants import TOC_FILENAME
from book_ocr.recovery.publication.vault.names import ascii_slug

UNRESOLVED_FLAG = "[unresolved]"


@dataclass(frozen=True, slots=True)
class BookVaultConventions:
    """The reading vault's contents note, its slug, and its plain unresolved flag."""

    home_note: str = TOC_FILENAME

    def slug(self, text: str) -> str:
        return ascii_slug(text)

    def shown(self, text: str) -> str:
        """Printed text with each machine token shown as a plain flag; the passage keeps it."""
        return MARKER.sub(UNRESOLVED_FLAG, text)


BOOK_VAULT = BookVaultConventions()


@dataclass(frozen=True, slots=True)
class BookPageLinks:
    """Folio labels, and where an index locator's printed page opens in the vault and PDF."""

    labels: PageLabels
    pages: PageMap
    page_href: PageHref

    def page_label(self, pdf_page: int) -> str:
        return self.labels.page(pdf_page)

    def index_place(self, locator: IndexLocator, up: str) -> str:
        return locator_place(locator, self.pages, self.labels, self.page_href, up)
