"""The region and table rows both reference page versions share, and a flow span.

A version 1 page and a version 2 page hold the same block fields; only how they
order the blocks differs. A flow span is one item of a version 2 page after the
page is flattened for scoring: its id, its kind, and the blocks it joins.
"""

from pydantic import Field, model_validator

from book_ocr.contracts.base import StrictRow


def _as_float(value: object) -> object:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return float(value)
    return value


class RefRegion(StrictRow):
    """An axis-aligned box in pixels of the rendered page, origin at the top left."""

    x0: float = Field(ge=0)
    y0: float = Field(ge=0)
    x1: float
    y1: float

    @model_validator(mode="before")
    @classmethod
    def _widen_ints(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        widened: dict[str, object] = {}
        for key, value in data.items():
            widened[str(key)] = _as_float(value) if key in {"x0", "y0", "x1", "y1"} else value
        return widened


class RefCell(StrictRow):
    """One table cell. A JSON string is the cell text with a span of one."""

    text: str
    colspan: int = Field(default=1, ge=1)
    rowspan: int = Field(default=1, ge=1)


class RefTable(StrictRow):
    """Row-major cell tree. Order is the tree the table metric edits."""

    rows: list[list[RefCell]] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def _cells_from_strings(cls, data: object) -> object:
        if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
            return data
        rows: list[object] = []
        for row in data["rows"]:
            if not isinstance(row, list):
                return data
            rows.append([{"text": cell} if isinstance(cell, str) else cell for cell in row])
        return {**data, "rows": rows}

    @model_validator(mode="after")
    def _rows_have_cells(self) -> "RefTable":
        if any(not row for row in self.rows):
            raise ValueError("a table row needs at least one cell")
        return self


class RefFlowSpan(StrictRow):
    """One reference item of a flattened version 2 page, by the block ids it joins."""

    item_id: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    block_ids: list[str] = Field(min_length=1)
