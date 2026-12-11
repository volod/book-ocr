"""The book title a running header repeats across chapters, when no title page survives.

Many books print the book title in the running header of one page side through every chapter.
That header text is the one that recurs in runs inside at least two top-level chapters and
is not itself a node title of the structure.
"""

from dataclasses import dataclass

from book_ocr.contracts.structure import DocumentStructure, StructureNode
from book_ocr.recovery.identity.words import words

MIN_CHAPTERS = 2


@dataclass(frozen=True, slots=True)
class HeaderTitle:
    text: str
    pdf_page: int
    block_id: str


_Run = tuple[int, int, str, str]  # PDF start, PDF end, text, first block


def header_title(structure: DocumentStructure) -> HeaderTitle | None:
    """The running header that names the book, or None."""
    chapters = [(child.pdf_start, child.pdf_end) for child in structure.hierarchy.children]
    best: tuple[int, int, HeaderTitle] | None = None
    for runs in _groups(structure).values():
        touched = _touched(chapters, runs)
        if touched < MIN_CHAPTERS:
            continue
        first = min(runs)
        candidate = HeaderTitle(" ".join(first[2].split()), first[0], first[3])
        if best is None or (touched, len(runs)) > best[:2]:
            best = (touched, len(runs), candidate)
    return best[2] if best is not None else None


def _groups(structure: DocumentStructure) -> dict[str, list[_Run]]:
    """Header runs by their words, leaving out headers that repeat a section title."""
    titles = {" ".join(words(node.title)) for node in _nodes(structure.hierarchy) if node.title}
    groups: dict[str, list[_Run]] = {}
    for header in structure.headers:
        key = " ".join(words(header.text))
        if key and key not in titles:
            groups.setdefault(key, []).append(
                (header.pdf_start, header.pdf_end, header.text, header.block_ids[0])
            )
    return groups


def _touched(chapters: list[tuple[int, int]], runs: list[_Run]) -> int:
    """How many chapters the runs overlap."""
    return sum(
        1 for low, high in chapters if any(start <= high and end >= low for start, end, *_ in runs)
    )


def header_texts(structure: DocumentStructure) -> list[str]:
    """Every running header text, for confirming a title."""
    return [header.text for header in structure.headers]


def _nodes(node: StructureNode) -> list[StructureNode]:
    found = [node]
    for child in node.children:
        found.extend(_nodes(child))
    return found
