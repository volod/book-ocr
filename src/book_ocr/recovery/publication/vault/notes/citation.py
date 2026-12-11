"""The citation a published result carries, and the extended name of each of its notes.

The vault notes and the corpus documents are cut from the same files, so both name a part of
the book the same way: its heading, the citation, and the pages it covers. A node the section
cap splits names its part. The default vault folder and slug come from the identity record, and
from the PDF name only for a run publication did not identify.
"""

import json

from book_ocr.contracts.structure import DocumentStructure, StructureNode
from book_ocr.recovery.identity.cite import extended_name
from book_ocr.recovery.publication.vault.names import book_slug, node_label
from book_ocr.recovery.publication.vault.notes.properties import (
    CITATION_PROPERTY,
    EXTENDED_NAME_PROPERTY,
    yaml_text,
)
from book_ocr.recovery.publication.vault.types import BookLoad, VaultFile

_BOOK_LEVEL = "book"
_OPEN = "---\n"


def default_slug(loaded: BookLoad) -> str:
    """The vault folder and slug: the identity's folder name, else the PDF name."""
    if loaded.identity is not None:
        return loaded.identity.folder_name
    return book_slug(loaded.pdf.name)


def loaded_citation(loaded: BookLoad) -> str:
    """The result's citation; empty for a run publication did not identify."""
    return loaded.identity.citation if loaded.identity is not None else ""


def note_parts(files: list[VaultFile]) -> list[tuple[int, int]]:
    """Each file's part number inside its structure node, from 1, and the node's part count."""
    totals: dict[str, int] = {}
    for file in files:
        totals[file.node.node_id] = totals.get(file.node.node_id, 0) + 1
    seen: dict[str, int] = {}
    parts: list[tuple[int, int]] = []
    for file in files:
        number = seen.get(file.node.node_id, 0) + 1
        seen[file.node.node_id] = number
        parts.append((number, totals[file.node.node_id]))
    return parts


def note_name(
    file: VaultFile, structure: DocumentStructure, citation: str, part: tuple[int, int]
) -> str:
    """`<heading> (part i of n). In: <citation> Pages <printed> (PDF <pdf>).`"""
    printed = printed_range(structure, file.pdf_start, file.pdf_end)
    return extended_name(
        heading_name(file.node), citation, printed, (file.pdf_start, file.pdf_end), part
    )


def book_name(structure: DocumentStructure, citation: str) -> str:
    """The extended name of the contents note, which covers the whole result."""
    start = structure.pages[0].pdf_page
    end = structure.pages[-1].pdf_page
    return extended_name("Contents", citation, printed_range(structure, start, end), (start, end))


def heading_name(node: StructureNode) -> str:
    """The heading as the structure numbers and titles it; empty for an untitled book node."""
    if node.level == _BOOK_LEVEL and not (node.title or node.number):
        return ""
    return node_label(node)


def printed_range(
    structure: DocumentStructure, start: int, end: int
) -> tuple[str | None, str | None]:
    """The printed pages of two PDF pages, only when the structure maps both."""
    by_page = {page.pdf_page: page.printed for page in structure.pages}
    first, last = by_page.get(start), by_page.get(end)
    return (first, last) if first is not None and last is not None else (None, None)


def cite_notes(
    docs: dict[str, str], structure: DocumentStructure, book: str, citation: str
) -> dict[str, str]:
    """The reading notes, each with the citation and its extended name in its properties.

    The contents and content notes already carry them; the generated lists and the page index
    gain a block. Such a note's name is its first heading, and it covers the whole result.
    """
    if not citation:
        return docs
    start, end = structure.pages[0].pdf_page, structure.pages[-1].pdf_page
    printed = printed_range(structure, start, end)
    cited: dict[str, str] = {}
    for rel, text in docs.items():
        if text.startswith(_OPEN):
            cited[rel] = text
            continue
        name = extended_name(_first_heading(text), citation, printed, (start, end))
        rows = [
            "---",
            f"book: {json.dumps(book)}",
            f"{CITATION_PROPERTY}: {yaml_text(citation)}",
            f"{EXTENDED_NAME_PROPERTY}: {yaml_text(name)}",
            "---",
            "",
        ]
        cited[rel] = "\n".join([*rows, text])
    return cited


def _first_heading(text: str) -> str:
    for line in text.split("\n"):
        if line.startswith("# "):
            return line[2:].strip()
    return ""
