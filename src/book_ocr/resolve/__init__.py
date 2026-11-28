"""Resolution of one page's block ledger into the text both renderings read."""

from book_ocr.resolve.apply import resolve_page
from book_ocr.resolve.primary import PrimaryChoice, choice_from_params

__all__ = ["PrimaryChoice", "choice_from_params", "resolve_page"]
