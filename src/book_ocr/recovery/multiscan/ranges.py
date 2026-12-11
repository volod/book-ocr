"""Printed pages as short ranges a reader scans: "1-5", "9", "iii-v"."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol

from book_ocr.recovery.multiscan.profile import printed_number


class Printed(Protocol):
    @property
    def printed(self) -> str | None: ...

    @property
    def scheme(self) -> str: ...


def printed_ranges(items: Sequence[Printed]) -> list[str]:
    """Consecutive printed numbers of one series joined into ranges, in the order given."""
    runs: list[tuple[int, int, str, str]] = []
    for item in items:
        number = printed_number(item.printed, item.scheme)
        if number is None or item.printed is None:
            continue
        series, value = number
        if runs and runs[-1][0] == series and runs[-1][1] + 1 == value:
            first = runs[-1][2]
            runs[-1] = (series, value, first, item.printed)
        else:
            runs.append((series, value, item.printed, item.printed))
    return [first if first == last else f"{first}-{last}" for _, _, first, last in runs]


@dataclass(frozen=True, slots=True)
class PrintedLabel:
    printed: str | None
    scheme: str


def missing_arabic(values: Iterable[int]) -> list[str]:
    """Ranges of the arabic page numbers between the lowest and highest given that are absent."""
    present = set(values)
    if not present:
        return []
    absent = [
        PrintedLabel(str(value), "arabic")
        for value in range(min(present), max(present) + 1)
        if value not in present
    ]
    return printed_ranges(absent)
