"""Names and limits for the Obsidian reading vault.

The page-link fragment is the one Obsidian documents. The 1.15 help
(obsidian.md/help/pdf and help/embeds) still describes ``#page=N`` on a PDF
link, the form the 0.10.8 release notes introduced on 2021-01-11:
``[[file.pdf#page=3]]`` opens page 3, counted from 1. Confirming that the app
honors the fragment is a later human task.
"""

from typing import Final

from book_ocr.recovery.document.flow.constants import FURNITURE_ROLES as FURNITURE_ROLES

VAULT_DIRNAME: Final = "vault"
TOC_FILENAME: Final = "00_Table_of_Contents.md"
CONTENT_DIRNAME: Final = "content"
ASSETS_DIRNAME: Final = "assets"
REVIEW_DIRNAME: Final = "review"
METADATA_DIRNAME: Final = "metadata"
SOURCE_DIRNAME: Final = "source"
SOURCE_PAGES_DIRNAME: Final = "pages"
RENDER_MANIFEST_FILENAME: Final = "render.json"
REFERENCE_FILENAME: Final = "reference.txt"
REFERENCE_REPORT_FILENAME: Final = "reference_links.json"
FLOW_RECORD_FILENAME: Final = "flow.json"
# Generated lists sit beside the contents, outside the reading-order chain.
LIST_FILENAMES: Final = (
    ("figure", "01_List_of_Figures.md", "Figures"),
    ("table", "02_List_of_Tables.md", "Tables"),
    ("equation", "03_List_of_Equations.md", "Equations"),
)

OBSIDIAN_VERSION: Final = "1.15"
PDF_PAGE_FRAGMENT: Final = "page"

# Resolved characters of one section file. A longer section becomes ordered
# page-range parts. The cap counts the resolved text, not the Markdown wrapper.
SECTION_CHAR_CAP: Final = 12000
SECTION_CAP_FLOOR: Final = 200

STRUCTURAL_ROLES: Final = frozenset(
    {
        "formula",
        "table",
        "figure",
        "caption",
        "footnote",
        "heading",
        "page-failed",
        "missing-block",
        "blank",
        "omission",
    }
)

HEADING_LEVEL: Final = {
    "part": 1,
    "chapter": 1,
    "section": 2,
    "subsection": 3,
    "page-range": 2,
    "book": 1,
}
LEVEL_ANCHOR: Final = {
    "part": "part",
    "chapter": "ch",
    "section": "sec",
    "subsection": "sub",
}
ITEM_ANCHOR: Final = {"figure": "fig", "table": "tbl", "equation": "eq"}

FILE_INDEX_WIDTH: Final = 4
ORDINAL_WIDTH: Final = 4
SLUG_LIMIT: Final = 60
# Scan-defect cuts. A pixel below DARK_LEVEL (of 255) is dark; a page this dark is lost ink.
DARK_LEVEL: Final = 64
DARK_PAGE_SHARE: Final = 0.85
# A page whose area is under this share of the book's median page is a partial scan.
PARTIAL_PAGE_AREA: Final = 0.6
# Two pages whose word 5-grams overlap this much hold the same text: the scan repeats a page.
DUPLICATE_OVERLAP: Final = 0.8
DUPLICATE_SHINGLE: Final = 5
DUPLICATE_MIN_WORDS: Final = 40
# Characters of a heading a scan-defect line quotes; a misread heading can run on for a page.
HEADING_TITLE_LIMIT: Final = 60
