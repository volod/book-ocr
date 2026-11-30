"""Index lines, including a column dump glued into one recognition line.

Some recognizers emit an index column as Python cells
``[{'type': '...', 'content': '...'}]`` joined end to end. Each cell's content
is one printed line. A content with an apostrophe is written in double quotes,
as Python writes it. A line that is not only those cells stays one line.
"""

import re

_CELL = re.compile(
    r"\[\{'type': '(?P<kind>[^']*)', 'content': "
    r"(?:'(?P<single>(?:\\'|[^'])*)'|\"(?P<double>(?:\\\"|[^\"])*)\")\}\]"
)


def index_segments(text: str) -> tuple[tuple[int, str], ...]:
    """``(offset, line)`` pairs. A glued column dump yields one pair per cell."""
    found: list[tuple[int, str]] = []
    offset = 0
    for raw in text.splitlines(keepends=True):
        body = raw[:-1] if raw.endswith("\n") else raw
        found.extend(_segments(body, offset))
        offset += len(raw)
    return tuple(found)


def _segments(body: str, offset: int) -> tuple[tuple[int, str], ...]:
    cells = _cells(body, offset)
    if cells is None:
        return ((offset, body),)
    return cells


def _cells(body: str, offset: int) -> tuple[tuple[int, str], ...] | None:
    if "'content':" not in body or not body.lstrip().startswith("[{"):
        return None
    matches = list(_CELL.finditer(body))
    if not matches or _CELL.sub("", body).strip():
        return None
    return tuple(_content(match, offset) for match in matches)


def _content(match: re.Match[str], offset: int) -> tuple[int, str]:
    group = "single" if match.group("single") is not None else "double"
    return offset + match.start(group), match.group(group)
