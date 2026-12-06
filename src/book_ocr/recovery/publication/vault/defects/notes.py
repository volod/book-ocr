"""The words a reader sees for a scan defect: at the top of the note it bites, and in Pages.

Every line says what is wrong, where (book page first, PDF page beside it), and what to do: which
copy to read, where the book continues, or that the scan must be checked. A defect that loses or
misplaces content is a warning callout; one that only informs (a blank or turned page) is an info
callout. Neither is a review marker: there is nothing to decide about the transcription.
"""

from collections.abc import Callable, Sequence

from book_ocr.contracts.scan_condition import INFO_KINDS, ScanDefect
from book_ocr.recovery.document.structure.folios.page_labels import PageLabels

# PDF page to a Markdown link (or plain label) that opens that page where the vault holds it.
PageLink = Callable[[int], str]
_GROUPED = {"blank": "Blank pages", "turned": "Pages turned in the scan, read upright"}
# Kinds worded in groups rather than one line each.
_SEPARATE = {"duplicate", "heading-order"}
_HEADINGS = (
    "Headings out of the book's section order (a page out of place, or a chapter outline or "
    "a table read as a heading; the notes after each may be filed under the wrong section)"
)


def note_callout(
    pages: set[int], defects: Sequence[ScanDefect], labels: PageLabels, link: PageLink
) -> str:
    """The callout for one note holding `pages`; empty when none of them has a defect."""
    own = [item for item in defects if item.pdf_page in pages]
    ahead = _ahead(pages, defects, labels, link)
    lines = [*_lines(own, labels, link), *ahead]
    if not lines:
        return ""
    warning = bool(ahead) or any(item.kind not in INFO_KINDS for item in own)
    head = "> [!warning] Scan defects on these pages" if warning else "> [!info] Scan notes"
    return "\n".join([head, *(f"> - {line}" for line in lines)])


def summary_lines(defects: Sequence[ScanDefect], labels: PageLabels, link: PageLink) -> list[str]:
    """One line per defect, duplicate runs and blank or turned pages grouped."""
    single = [d for d in defects if d.kind not in _GROUPED and d.kind != "heading-order"]
    lines = _lines(single, labels, link)
    headings = [item for item in defects if item.kind == "heading-order"]
    if headings:
        named = (f"{item.title.split(' ')[0]} on {link(item.pdf_page)}" for item in headings)
        lines.append(f"{_HEADINGS}: " + ", ".join(named) + ".")
    for kind, title in _GROUPED.items():
        pages = [item.pdf_page for item in defects if item.kind == kind]
        if pages:
            lines.append(f"{title}: " + ", ".join(labels.page(page) for page in pages) + ".")
    return lines


def short(item: ScanDefect) -> str:
    """The Pages table's condition cell."""
    words = {
        "duplicate": f"repeats PDF {item.other_pdf_page}",
        "missing-pages": f"follows a gap: {printed_pages(item)} not in the scan",
        "skipped-numbers": f"after {printed_pages(item)}, skipped in print",
        "missing-chapter": f"chapter {item.title} is in that gap",
        "unrecognized-chapter": f"chapter {item.title} starts here; heading not recognized",
        "out-of-order": f"out of order after PDF {item.other_pdf_page}",
        "repeated-folio": f"same printed number as PDF {item.other_pdf_page}",
        "heading-order": f"heading {item.title.split(' ')[0]} out of section order",
        "blank": "blank",
        "dark": f"dark ({item.measure})",
        "partial": "partial scan",
        "turned": "turned, read upright",
    }
    return words[item.kind]


def _lines(items: list[ScanDefect], labels: PageLabels, link: PageLink) -> list[str]:
    lines: list[str] = []
    for run in _runs([item for item in items if item.kind == "duplicate"]):
        first, last = run[0], run[-1]
        own = labels.span(first.pdf_page, last.pdf_page)
        copy = labels.span(_other(first), _other(last))
        many = len(run) > 1
        lines.append(
            f"{own} {'repeat' if many else 'repeats'} {copy}: the scan holds "
            f"{'these pages' if many else 'this page'} twice. "
            f"The first copy starts at {link(_other(first))}."
        )
    groups: dict[tuple[int, tuple[str, str]], list[ScanDefect]] = {}
    for item in items:
        if item.kind == "heading-order":
            groups.setdefault(
                (item.pdf_page, (item.section_before, item.section_after)), []
            ).append(item)
    lines.extend(_headings(group, labels) for group in groups.values())
    lines.extend(_one(item, labels, link) for item in items if item.kind not in _SEPARATE)
    return lines


def _one(item: ScanDefect, labels: PageLabels, link: PageLink) -> str:
    here = labels.page(item.pdf_page)
    before = labels.page(item.other_pdf_page) if item.other_pdf_page is not None else ""
    printed = item.printed_span()
    pages = printed_pages(item)
    text = {
        "missing-pages": (
            f"Printed {pages} {_are(item)} not in the scan. They belong between {before} and "
            f"{here}, "
            "so text running across this point is broken."
        ),
        "missing-chapter": (
            f"Chapter {item.title}, which the contents lists from p. {printed}, falls in "
            "those missing pages: the vault has none of it."
        ),
        "unrecognized-chapter": (
            f"The contents lists chapter {item.title} from p. {printed}, which is {here}, "
            "but its heading was not recognized on the scan. Until the next recognized "
            "chapter, its notes are named after the part before it."
        ),
        "skipped-numbers": (
            f"Printed numbers jump from {before} to {here}, but the text runs on across the "
            f"jump and the contents lists nothing on {pages}: the printer skipped these "
            "numbers, and no page seems to be lost."
        ),
        "out-of-order": (
            f"{here} follows {before} in the scan: the pages are out of order here. "
            "Read by printed number for the book's order."
        ),
        "repeated-folio": (
            f"{here} carries the same printed number as {before} with different text: "
            "a printing error or a misread number."
        ),
        "blank": f"{here} is blank in the scan.",
        "dark": (
            f"{here} is almost entirely dark in the scan ({item.measure} of it): "
            "its text may be lost. Check the scan."
        ),
        "partial": (
            f"{here} is smaller than the book's other pages ({item.measure}): the scan may "
            "hold only part of it. Check the scan."
        ),
        "turned": f"{here} is turned in the scan (printed sideways or scanned upside down); "
        "it was read upright.",
    }
    return text[item.kind]


def _headings(group: list[ScanDefect], labels: PageLabels) -> str:
    """One line for the headings out of order on one page, between the same two in-order ones."""
    after, before = group[0].section_before, group[0].section_after
    here = labels.page(group[0].pdf_page)
    many = len(group) > 1
    named = "; ".join(item.title for item in group)
    place = " and ".join(
        part
        for part in (f"after {after}" if after else "", f"before {before}" if before else "")
        if part
    )
    where = f": in the scan {'they come' if many else 'it comes'} {place}" if place else ""
    return (
        f"{'Headings' if many else 'Heading'} {named} on {here} "
        f"{'are' if many else 'is'} out of the book's section order{where}. Either this page "
        f"is out of place, or {'they were' if many else 'the heading was'} read from a chapter "
        "outline or a table. The notes from here to the next heading may be filed under the "
        "wrong section."
    )


def _ahead(
    pages: set[int], defects: Sequence[ScanDefect], labels: PageLabels, link: PageLink
) -> list[str]:
    """Lines for a note that holds the page before a gap, or the first copy of a repeat."""
    lines: list[str] = []
    for item in defects:
        if item.kind == "missing-pages" and item.other_pdf_page in pages:
            lines.append(
                f"After {labels.page(item.other_pdf_page)}, printed {printed_pages(item)} "
                f"{_are(item)} not in the scan. The book continues at {link(item.pdf_page)}."
            )
    originals = [
        item for item in defects if item.kind == "duplicate" and item.other_pdf_page in pages
    ]
    for run in _runs(originals):
        first, last = run[0], run[-1]
        verb = "appear" if len(run) > 1 else "appears"
        lines.append(
            f"{labels.span(_other(first), _other(last))} {verb} again at "
            f"{labels.span(first.pdf_page, last.pdf_page)}: this is the first copy."
        )
    return lines


def _runs(items: list[ScanDefect]) -> list[list[ScanDefect]]:
    """Consecutive duplicates whose first copies are consecutive too."""
    runs: list[list[ScanDefect]] = []
    for item in sorted(items, key=lambda entry: entry.pdf_page):
        last = runs[-1][-1] if runs else None
        if (
            last is not None
            and item.pdf_page == last.pdf_page + 1
            and _other(item) == _other(last) + 1
        ):
            runs[-1].append(item)
        else:
            runs.append([item])
    return runs


def _other(item: ScanDefect) -> int:
    if item.other_pdf_page is None:
        raise ValueError(f"{item.kind} on PDF {item.pdf_page} names no other page")
    return item.other_pdf_page


def printed_pages(item: ScanDefect) -> str:
    """`pp. 527-565`, or `p. 12` for one printed page."""
    printed = item.printed_span()
    return f"pp. {printed}" if "-" in printed else f"p. {printed}"


def _are(item: ScanDefect) -> str:
    return "are" if "-" in item.printed_span() else "is"
