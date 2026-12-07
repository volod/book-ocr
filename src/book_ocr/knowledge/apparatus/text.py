"""The apparatus readers' view of book-ocr's unresolved-reading tokens."""

from book_ocr.contracts.markers import MARKER


def unmarked(text: str) -> str:
    """The text with every marker token read as one letter, for shape checks only."""
    return MARKER.sub("x", text)
