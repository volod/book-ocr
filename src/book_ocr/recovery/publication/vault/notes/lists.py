"""Lists of figures, tables, and equations, one file per kind.

Each row is one inventory item and links to that item's own anchor. Two
figures that share a number both appear, distinguished by the page they were
read on. A prose mention of that number stays plain: the list is not a guess
about which one the sentence meant.
"""

from book_ocr.recovery.document.structure.folios.page_labels import PageLabels
from book_ocr.recovery.publication.citations.catalog import Catalog, ListRow
from book_ocr.recovery.publication.vault.constants import CONTENT_DIRNAME, LIST_FILENAMES


def render_lists(catalog: Catalog, labels: PageLabels) -> dict[str, str]:
    """Relative path to one Markdown list per figure, table, and equation kind."""
    return {
        filename: _page(title, catalog.rows.get(kind, ()), labels)
        for kind, filename, title in LIST_FILENAMES
    }


def _page(title: str, rows: tuple[ListRow, ...], labels: PageLabels) -> str:
    body = "None." if not rows else "\n".join(_item(row, labels) for row in rows)
    return f"# {title}\n\n{body}\n"


def _item(row: ListRow, labels: PageLabels) -> str:
    href = f"{CONTENT_DIRNAME}/{row.stem}.md#^{row.anchor}"
    return f"- [{row.number}]({href}), {labels.page(row.pdf_page)}"
