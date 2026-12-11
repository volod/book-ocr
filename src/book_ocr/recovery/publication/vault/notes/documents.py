"""Content notes, the table of contents, and the navigation that joins them.

Every content note opens and closes with the same links: contents, the
neighbouring notes, and the PDF page the note starts on. Its properties
(`notes/properties.py`) carry the book's citation and the note's extended name.
"""

from dataclasses import replace

from book_ocr.contracts.structure import DocumentStructure, StructureNode
from book_ocr.recovery.document.flow.types import FlowRules
from book_ocr.recovery.document.structure.folios.page_labels import UNNUMBERED_LABEL, PageLabels
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar
from book_ocr.recovery.publication.vault.constants import (
    CONTENT_DIRNAME,
    HEADING_LEVEL,
    LIST_FILENAMES,
    TOC_FILENAME,
)
from book_ocr.recovery.publication.vault.defects.notes import note_callout
from book_ocr.recovery.publication.vault.names import node_label
from book_ocr.recovery.publication.vault.notes.citation import book_name, note_name, note_parts
from book_ocr.recovery.publication.vault.notes.lists import render_lists
from book_ocr.recovery.publication.vault.notes.page_index import (
    PAGE_INDEX_FILENAME,
    PAGE_INDEX_TITLE,
    Holders,
    page_holders,
    page_link,
    render_page_index,
)
from book_ocr.recovery.publication.vault.notes.properties import NoteProperties, front_matter
from book_ocr.recovery.publication.vault.notes.references import ReferenceCounts, apply_references
from book_ocr.recovery.publication.vault.notes.segment import Span, pack_flow
from book_ocr.recovery.publication.vault.text.continuity import cut_links, note_cuts
from book_ocr.recovery.publication.vault.text.flow_record import attach_flow
from book_ocr.recovery.publication.vault.text.prose import render_units
from book_ocr.recovery.publication.vault.types import RenderContext, Unit, VaultFile
from book_ocr.recovery.review.spans.markers import parse_markers


def layout_files(spans: list[Span], cap: int, book: str, ctx: RenderContext) -> list[VaultFile]:
    """One note per section part, in reading order, with its body already rendered."""
    ruled = [(span, _rules(span, ctx)) for span in spans]
    packed = [
        (span, rules, *pack_flow(span, cap, ctx.content_href, rules, ctx.flow_numbers))
        for span, rules in ruled
    ]
    files: list[VaultFile] = []
    used: set[str] = set()
    seen: set[int] = set()
    opened: set[str] = set()
    joins: list[bool] = []
    index = 1
    for span, rules, parts, entries in packed:
        opening = span.node.node_id not in opened
        first = len(files)
        for units in parts:
            files.append(_file(index, span, units, ctx, used, seen, opening))
            joins.append(rules.joins)
            index += 1
        attach_flow(files[first:], entries)
        opened.add(span.node.node_id)
    _render_bodies(files, joins, ctx)
    return files


def _render_bodies(files: list[VaultFile], joins: list[bool], ctx: RenderContext) -> None:
    """Each note's body, with links where a paragraph continues in another note."""
    cites = (ctx.flow_rules or FlowRules()).cites
    cuts = note_cuts([file.units for file in files], joins, cites)
    after, before = cut_links(cuts, files, ctx.labels)
    for number, file in enumerate(files):
        body = render_units(
            file.units,
            ctx,
            file.page_anchors,
            before={unit: line for (note, unit), line in before.items() if note == number},
            after={unit: line for (note, unit), line in after.items() if note == number},
        )
        if file.opening and not any(unit.role == "heading" for unit in file.units):
            body = _title(file.node, body)
        file.body = body
        file.review_count = _reviews(body)


def _rules(span: Span, ctx: RenderContext) -> FlowRules:
    rules = ctx.flow_rules or FlowRules()
    if span.node.title.casefold() in ctx.index_titles:
        return replace(rules, joins=False)
    return rules


def render_markdown(
    files: list[VaultFile],
    structure: DocumentStructure,
    ctx: RenderContext,
    grammar: ReferenceGrammar,
    hubs: tuple[tuple[str, str], ...] = (),
) -> tuple[dict[str, str], ReferenceCounts]:
    """Relative path to Markdown, including the contents and the generated lists.

    ``hubs`` are further ``(title, file)`` links the contents lists after the generated lists.
    """
    counts, catalog = apply_references(files, structure, grammar)
    docs = {TOC_FILENAME: _toc(files, structure, ctx, hubs)}
    docs.update(render_lists(catalog, ctx.labels))
    pages = [(page.pdf_page, page.page_id) for page in structure.pages]
    holders = page_holders(files)
    docs[PAGE_INDEX_FILENAME] = render_page_index(holders, ctx, pages)
    parts = note_parts(files)
    for index, file in enumerate(files):
        docs[f"{CONTENT_DIRNAME}/{file.stem}.md"] = _wrap(
            index, files, structure, ctx, (holders, parts[index])
        )
    return docs, counts


def _file(
    index: int,
    span: Span,
    units: list[Unit],
    ctx: RenderContext,
    used: set[str],
    seen: set[int],
    opening: bool,
) -> VaultFile:
    start, end = _range(units, span.node)
    stem = _unique(ctx.names.note(index, span.node, start, end), used)
    page_anchors = _local_page_anchors(units, seen, index)
    return VaultFile(
        stem, span.node, units, start, end, span.depth, opening=opening, page_anchors=page_anchors
    )


def _local_page_anchors(units: list[Unit], seen: set[int], note_index: int) -> dict[int, str]:
    anchors: dict[int, str] = {}
    for unit in units:
        for block in unit.blocks:
            page = block.pdf_page
            if page not in anchors:
                label = block.page_id
                anchors[page] = f"{label}-note-{note_index}" if page in seen else label
                seen.add(page)
    return anchors


def _wrap(
    index: int,
    files: list[VaultFile],
    structure: DocumentStructure,
    ctx: RenderContext,
    held_part: tuple[Holders, tuple[int, int]],
) -> str:
    file = files[index]
    holders, part = held_part
    printed_start, printed_end = _printed(structure, file.pdf_start, file.pdf_end)
    named = note_name(file, structure, ctx.citation, part) if ctx.citation else ""
    matter = front_matter(
        NoteProperties(
            ctx.book,
            file.node.node_id,
            file.pdf_start,
            file.pdf_end,
            printed_start,
            printed_end,
            file.review_count,
            ctx.citation,
            named,
        )
    )
    nav = _nav(index, files, structure, ctx)
    held = {page for page, (holder, _anchor) in holders.items() if holder is file}
    link = page_link(holders, ctx.labels, "")
    callout = note_callout(held, ctx.defects, ctx.labels, link)
    body = f"{callout}\n\n{file.body}" if callout else file.body
    return f"{matter}\n\n{nav}\n\n{body}\n\n{nav}\n"


def _nav(
    index: int, files: list[VaultFile], structure: DocumentStructure, ctx: RenderContext
) -> str:
    file = files[index]
    bits = [f"[Contents](../{TOC_FILENAME})"]
    if index > 0:
        bits.append(f"[Previous]({files[index - 1].stem}.md)")
    if index + 1 < len(files):
        bits.append(f"[Next]({files[index + 1].stem}.md)")
    label = ctx.labels.span(file.pdf_start, file.pdf_end)
    bits.append(f"[{label}]({ctx.content_href(file.pdf_start)})")
    if ctx.fallback:
        bits.extend(_page_links(file, ctx))
    return " | ".join(bits)


def _toc(
    files: list[VaultFile],
    structure: DocumentStructure,
    ctx: RenderContext,
    hubs: tuple[tuple[str, str], ...],
) -> str:
    start = structure.pages[0].pdf_page
    end = structure.pages[-1].pdf_page
    printed_start, printed_end = _printed(structure, start, end)
    named = book_name(structure, ctx.citation) if ctx.citation else ""
    matter = front_matter(
        NoteProperties(
            ctx.book, "book", start, end, printed_start, printed_end, 0, ctx.citation, named
        )
    )
    nav = _toc_nav(files, ctx, start, end, structure)
    lines = _toc_lines(structure.hierarchy, _by_node(files), ctx.labels)
    hierarchy = "\n".join(lines) if lines else "No sections were rendered."
    links = [*_list_links(), *(f"- [{title}]({filename})" for title, filename in hubs)]
    # The contents note opens with the citation of the book it holds.
    cited = f"{ctx.citation}\n\n" if ctx.citation else ""
    body = "# Contents\n\n" + cited + "\n".join(links) + "\n\n" + hierarchy
    return f"{matter}\n\n{nav}\n\n{body}\n\n{nav}\n"


def _toc_nav(
    files: list[VaultFile],
    ctx: RenderContext,
    start: int,
    end: int,
    structure: DocumentStructure,
) -> str:
    bits: list[str] = []
    if files:
        bits.append(f"[Next]({CONTENT_DIRNAME}/{files[0].stem}.md)")
    bits.append(f"[{ctx.labels.span(start, end)}]({ctx.toc_href(start)})")
    return " | ".join(bits)


def _toc_lines(
    node: StructureNode, by_node: dict[str, list[VaultFile]], labels: PageLabels
) -> list[str]:
    lines: list[str] = []
    if node.level == "book":
        lines.extend(_book_items(by_node.get(node.node_id, []), labels))
        child_depth = 0
    else:
        lines.extend(_item(node, by_node.get(node.node_id, []), 0, labels))
        child_depth = 1
    for child in node.children:
        lines.extend(_child_lines(child, by_node, child_depth, labels))
    return lines


def _child_lines(
    node: StructureNode, by_node: dict[str, list[VaultFile]], depth: int, labels: PageLabels
) -> list[str]:
    lines = _item(node, by_node.get(node.node_id, []), depth, labels)
    for child in node.children:
        lines.extend(_child_lines(child, by_node, depth + 1, labels))
    return lines


def _list_links() -> list[str]:
    lists = [f"- [{title}]({filename})" for _kind, filename, title in LIST_FILENAMES]
    return [*lists, f"- [{PAGE_INDEX_TITLE} and scan condition]({PAGE_INDEX_FILENAME})"]


def _book_items(files: list[VaultFile], labels: PageLabels) -> list[str]:
    shown = [file for file in files if file.opening] or files
    return [f"- [{_note_label(file, labels)}]({CONTENT_DIRNAME}/{file.stem}.md)" for file in shown]


def _item(node: StructureNode, files: list[VaultFile], depth: int, labels: PageLabels) -> list[str]:
    pad = "  " * depth
    label = node_label(node)
    shown = [file for file in files if file.opening]
    if not shown:
        return [f"{pad}- {label}"]
    lines = [f"{pad}- [{label}]({CONTENT_DIRNAME}/{shown[0].stem}.md)"]
    for extra in shown[1:]:
        lines.append(
            f"{pad}  - [{labels.span(extra.pdf_start, extra.pdf_end)}]"
            f"({CONTENT_DIRNAME}/{extra.stem}.md)"
        )
    return lines


def _note_label(file: VaultFile, labels: PageLabels) -> str:
    if file.node.level == "book":
        return labels.span(file.pdf_start, file.pdf_end)
    return node_label(file.node)


def _title(node: StructureNode, body: str) -> str:
    level = HEADING_LEVEL.get(node.level, 2)
    heading = f"{'#' * level} {node_label(node)}"
    return f"{heading}\n\n{body}" if body else heading


def _page_links(file: VaultFile, ctx: RenderContext) -> list[str]:
    links: list[str] = []
    seen: list[str] = []
    for unit in file.units:
        for block in unit.blocks:
            if block.page_id in seen or block.pdf_page not in ctx.pages_with_images:
                continue
            seen.append(block.page_id)
            folio = ctx.labels.folio(block.pdf_page)
            text = (
                f"scan {folio}"
                if folio and folio != UNNUMBERED_LABEL
                else f"scan PDF {block.pdf_page}"
            )
            name = ctx.names.page_image(block.pdf_page, block.page_id)
            links.append(f"[{text}](../source/pages/{name})")
    return links


def _printed(structure: DocumentStructure, start: int, end: int) -> tuple[str | None, str | None]:
    by_page = {page.pdf_page: page.printed for page in structure.pages}
    return by_page.get(start), by_page.get(end)


def _reviews(body: str) -> int:
    return len(parse_markers(body)) + body.count("[!page-failed]") + body.count("[!figure-missing]")


def _range(units: list[Unit], node: StructureNode) -> tuple[int, int]:
    pages = [block.pdf_page for unit in units for block in unit.blocks]
    if not pages:
        return node.pdf_start, node.pdf_end
    return min(pages), max(pages)


def _by_node(files: list[VaultFile]) -> dict[str, list[VaultFile]]:
    grouped: dict[str, list[VaultFile]] = {}
    for file in files:
        grouped.setdefault(file.node.node_id, []).append(file)
    return grouped


def _unique(stem: str, used: set[str]) -> str:
    name = stem
    suffix = 2
    while name in used:
        name = f"{stem}-{suffix}"
        suffix += 1
    used.add(name)
    return name
