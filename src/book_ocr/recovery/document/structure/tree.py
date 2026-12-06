"""Assemble the hierarchy and the page-range fallback.

A heading observed on a page can be a node. A contents entry that matches one is evidence
for that node. A contents entry that matches nothing is a conflict and is not a node.
"""

import re

from book_ocr.contracts.structure import (
    NODE_EVIDENCE,
    RunningHeader,
    StructureConflict,
    StructureNode,
)
from book_ocr.recovery.document.structure.constants import BOOK_TITLE
from book_ocr.recovery.document.structure.draft import RANK, Draft, evidence_of, level_of
from book_ocr.recovery.document.structure.hierarchy.contents import Entry
from book_ocr.recovery.document.structure.hierarchy.headings import Heading
from book_ocr.recovery.document.structure.hierarchy.reconcile import reconcile, unmatched_contents

# An unnumbered node's id carries at most this many characters of its title.
_TITLE_SLUG_LIMIT = 40


def build_hierarchy(
    pages: list[int],
    headings: list[Heading],
    entries: list[Entry],
    headers: list[RunningHeader],
    printed_of: dict[int, str | None],
) -> tuple[StructureNode, list[StructureConflict]]:
    """The book tree and every recorded disagreement."""
    if not headings:
        root = _fallback(pages, headers)
        return _model(root, printed_of), unmatched_contents(entries)
    nodes = [_from_heading(item) for item in headings]
    _ends(nodes, pages)
    conflicts = reconcile(entries, nodes, headers, printed_of)
    root = _link(pages, nodes)
    return _model(root, printed_of), conflicts


def _from_heading(item: Heading) -> Draft:
    return Draft(
        item.level,
        item.number,
        item.title,
        item.pdf_page,
        item.pdf_page,
        item.block_id,
        [item.evidence],
        item.evidence == "typography",
    )


def _ends(nodes: list[Draft], pages: list[int]) -> None:
    for index, node in enumerate(nodes):
        end = _run_end(node.pdf_start, pages)
        for later in nodes[index + 1 :]:
            if later.pdf_start > end:
                break
            if RANK[later.level] <= RANK[node.level]:
                end = _cut(node.pdf_start, later.pdf_start)
                break
        node.pdf_end = max(node.pdf_start, end)


def _run_end(start: int, pages: list[int]) -> int:
    """The last configured page in the same contiguous run as `start`.

    A sample that skips a span of PDF pages does not extend a chapter across the hole.
    """
    end = start
    for pdf in pages:
        if pdf <= end:
            continue
        if pdf > end + 1:
            break
        end = pdf
    return end


def _cut(start: int, later: int) -> int:
    if later > start:
        return later - 1
    return start


def _link(pages: list[int], nodes: list[Draft]) -> Draft:
    root = Draft("book", "", BOOK_TITLE, pages[0], pages[-1], None, ["root"], False)
    stack = [root]
    for node in nodes:
        while _closed(stack[-1], node):
            stack.pop()
        stack[-1].children.append(node)
        stack.append(node)
    return root


def _closed(parent: Draft, node: Draft) -> bool:
    """Pop a parent that this heading does not belong under."""
    if parent.level == "book":
        return False
    if RANK[parent.level] >= RANK[node.level]:
        return True
    return parent.pdf_end + 1 < node.pdf_start


def _fallback(pages: list[int], headers: list[RunningHeader]) -> Draft:
    labels = _labels(pages, headers)
    children = [_range(text, group) for text, group in _groups(pages, labels)]
    return Draft(
        "book", "", BOOK_TITLE, pages[0], pages[-1], None, ["root", "fallback"], True, children
    )


def _labels(pages: list[int], headers: list[RunningHeader]) -> dict[int, str]:
    label = {pdf: "" for pdf in pages}
    for span in headers:
        for pdf in pages:
            if span.pdf_start <= pdf <= span.pdf_end and len(span.text) > len(label[pdf]):
                label[pdf] = span.text
    return label


def _groups(pages: list[int], labels: dict[int, str]) -> list[tuple[str, list[int]]]:
    groups: list[tuple[str, list[int]]] = []
    for pdf in pages:
        text = labels[pdf]
        if groups and groups[-1][0] == text and pdf == groups[-1][1][-1] + 1:
            groups[-1][1].append(pdf)
        else:
            groups.append((text, [pdf]))
    return groups


def _range(text: str, group: list[int]) -> Draft:
    title = f"Page {group[0]}" if len(group) == 1 else f"Pages {group[0]}-{group[-1]}"
    evidence = ["fallback"]
    if text:
        title = f"{title}: {text}"
        evidence.append("running-header")
    return Draft("page-range", "", title, group[0], group[-1], None, evidence, True)


def _model(node: Draft, printed_of: dict[int, str | None], node_id: str = "book") -> StructureNode:
    return StructureNode(
        node_id=node_id,
        level=level_of(node.level),
        number=node.number,
        title=node.title,
        pdf_start=node.pdf_start,
        pdf_end=node.pdf_end,
        printed_start=printed_of.get(node.pdf_start),
        printed_end=printed_of.get(node.pdf_end),
        block_id=node.block_id,
        evidence=[evidence_of(name) for name in _order(node.evidence)],
        fallback=node.fallback,
        children=[
            _model(child, printed_of, child_id)
            for child, child_id in zip(
                node.children, _child_ids(node_id, node.children), strict=True
            )
        ],
    )


def _child_ids(parent: str, children: list[Draft]) -> list[str]:
    """One id per child that no sibling, and so no other node, holds.

    A numbered node is named by its number (`chapter-17`, `section-17-1`, `chapter-c`) and keeps
    that name: a contents link to chapter 17 must reach it. An unnumbered one is named by its
    title (`chapter-references`). A name already taken, by a number the scan repeats or a title
    the book repeats, takes the next free `-2`, `-3` in reading order.
    """
    stems = [_stem(child, index) for index, child in enumerate(children, start=1)]
    taken = {stem for stem, child in zip(stems, children, strict=True) if child.number}
    used: set[str] = set()
    found: list[str] = []
    for stem, child in zip(stems, children, strict=True):
        name = stem
        if stem in used or (not child.number and stem in taken):
            name = _free(stem, used | taken)
        used.add(name)
        found.append(f"{parent}/{name}")
    return found


def _stem(node: Draft, ordinal: int) -> str:
    if node.number:
        slug = _slug(node.number.replace(".", "-"))
    else:
        slug = _slug(node.title)[:_TITLE_SLUG_LIMIT].strip("-")
    return f"{node.level}-{slug or f'{ordinal:02d}'}"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _free(stem: str, taken: set[str]) -> str:
    suffix = 2
    while f"{stem}-{suffix}" in taken:
        suffix += 1
    return f"{stem}-{suffix}"


def _order(names: list[str]) -> list[str]:
    sequence = [str(name) for name in NODE_EVIDENCE]

    def key(name: str) -> int:
        if name in sequence:
            return sequence.index(name)
        return len(sequence)

    return sorted(set(names), key=key)
