"""Names for the corpus projection of one scanned book."""

from typing import Final

from book_ocr.contracts.projection import BOOK_OCR_PARSER

# Existing consumers can use the original import while switching to the export contract.
PARSER: Final = BOOK_OCR_PARSER

SOURCE_SYSTEM: Final = "book-ocr"
LOGICAL_KEY_FIELD: Final = "book_logical_key"
ID_WIDTH: Final = 16
