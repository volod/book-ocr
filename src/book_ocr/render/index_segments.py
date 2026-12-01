"""Index lines with the offset where each one starts in its document.

An earlier reader also split a column that MinerU's middle-JSON parser had written as a Python
list representation (``[{'type': 'text', 'content': ...}]``). The parser now reads those nested
lines as lines (parser revision 2), so an index arrives one printed line per line.
"""


def index_segments(text: str) -> tuple[tuple[int, str], ...]:
    """``(offset, line)`` pairs, one per line, without the line break."""
    found: list[tuple[int, str]] = []
    offset = 0
    for raw in text.splitlines(keepends=True):
        found.append((offset, raw.rstrip("\r\n")))
        offset += len(raw)
    return tuple(found)
