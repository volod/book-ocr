"""The machine token a projected document carries where recovery could not adopt the scan.

A consumer must treat the characters a marker covers as never read: a gold span or an answer
grounded on one is not evidence. The reason names why; the block id and offsets locate the span in
that block's primary reading.
"""

import re

_MARKER_NAME = "book-ocr-marker"
MARKER_PREFIX = "{{" + _MARKER_NAME + ":"
MARKER_PREFIX_PATTERN = rf"\{{\{{{_MARKER_NAME}:"
MARKER_REASONS = (
    "unresolved",
    "empty",
    "low-confidence",
    "orphaned",
    "omission",
    "page-failed",
    "blank",
)

MARKER = re.compile(
    rf"{MARKER_PREFIX_PATTERN}({'|'.join(MARKER_REASONS)}):([^:}}]+):(\d+)-(\d+)\}}\}}"
)


def marker_token(reason: str, block_id: str, start: int, end: int) -> str:
    """One machine marker. The offsets are into the block's primary reading."""
    return f"{MARKER_PREFIX}{reason}:{block_id}:{start}-{end}}}}}"
