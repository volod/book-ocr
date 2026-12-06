"""Index lines: headings with printed pages, see and see-also clauses, and sub-entries.

The page tails and the indent are read by the same parser the vault linker and the reference
sidecar use. A ``see`` or ``see also`` clause, at the end of a line or in parentheses, is blanked
out first, keeping every offset, so the tail parser never reads a cross-reference as a term.
``X, see Y`` with no pages makes X an alias of Y; ``See also Y`` relates the heading to Y.

A sub-entry is a locator of its heading, and a structural link when it names a term of its own.
It is read from the indent. When recognition kept almost no indent, it is read from the case and
the alphabetical order the index prints (``index_case``). The index may span several documents;
a heading carries across them. A cross-reference printed on a sub-entry relates its heading. A ``see`` names
one heading, which may itself be ``Heading, sub-entry``; ``see also`` lists several, separated by
semicolons when it has any and by commas otherwise.

An entry printed over several lines is read as one line (``index_wraps``): a word broken by a
hyphen is read whole. A heading is a concept only when the index prints pages for it, its
sub-entries, or a cross-reference. A line the layout engine cut off -- a trailing hyphen, an
unclosed or unopened parenthesis, with no line that finishes it -- names no term. Neither does a
heading no label fits, nor one whose label ends in a preposition or a conjunction: a layout
engine joined its first sub-entry to it. Each such heading still holds the sub-entries below
it, so they cannot attach to the heading before. A letter heading (``## D``) ends the heading
before it.
"""

import re
from dataclasses import dataclass, field

from book_ocr.knowledge.apparatus.index_case import (
    by_case,
    case_headings,
    inverted_name,
    letter_headings,
)
from book_ocr.knowledge.apparatus.index_wraps import Cut, joined, spliced
from book_ocr.knowledge.apparatus.text import unmarked
from book_ocr.knowledge.core.ontology.claims import (
    AliasClaim,
    Claims,
    Locator,
    RelationClaim,
    Span,
    TermClaim,
    list_items,
    trimmed,
)
from book_ocr.knowledge.core.ontology.documents import SourceDoc
from book_ocr.knowledge.core.ontology.terms import concept_key, is_label
from book_ocr.recovery.publication.citations.index_segments import index_segments
from book_ocr.recovery.publication.citations.index_terms import IndexLine, index_lines
from book_ocr.recovery.publication.projection.locations import PageTarget

_PAREN_CLAUSE = re.compile(r"(?i)\(\s*see\s+(?P<also>also\s+)?(?P<targets>[^()]+?)\s*\)")
_TAIL_CLAUSE = re.compile(
    r"(?i)(?:[,.;]\s*|\s+)\bsee\s+(?P<also>also\s+)?(?P<targets>[^()]+?)\.?\s*$"
)
_LEADER = re.compile(r"\s*\.{2,}")
_GLUED = re.compile(r"(?i)\s(?:of|for|in|on|to|with|by|from|as|at|and|vs\.?)$")
_BARE_RANGE = re.compile(r"\s+\d+\s*[-\u2013]\s*\d+\s*$")
# An abbreviation's full stop ends no sentence: ``vs. altitude`` is a sub-entry.
_ABBREVIATION = re.compile(r"(?i)\b(vs|e\.g|i\.e|cf)\.")
METHOD = "index-line"
# A clause: its line's start and end, its targets' start and end, whether it is see also, and
# where the clause opens.
Clause = tuple[int, int, int, int, bool, int]
# A found clause: targets' start and end, see also, and where it opens.
Found = tuple[int, int, bool, int]


@dataclass(slots=True)
class _Pass:
    """What one index read carries from line to line and from document to document."""

    printed_pages: dict[str, PageTarget]
    # Per document, what a label leaves out where a word wraps across lines.
    cuts: dict[str, tuple[Cut, ...]]
    by_case: bool
    # Line positions case and order mark as headings; every other line sits under one.
    heads: set[int]
    claims: Claims = field(default_factory=Claims)
    headings: dict[tuple[str, int, int], TermClaim] = field(default_factory=dict)
    current: TermClaim | None = None
    # Headings whose label runs into a sub-entry: they hold their sub-entries and name no term.
    glued: set[int] = field(default_factory=set)


def index_claims(docs: list[SourceDoc], printed_pages: dict[str, PageTarget]) -> Claims:
    """Every heading, cross-reference, and sub-entry of the index documents, in order."""
    read = [(doc, *_blank(doc)) for doc in docs]
    cuts = {doc.doc_id: doc_cuts for doc, _blanked, _clauses, doc_cuts in read}
    lines = [
        (doc, clauses, line)
        for doc, blanked, clauses, _cuts in read
        for line in index_lines(blanked)
    ]
    indented = sum(line.parent_start is not None for _doc, _clauses, line in lines)
    terms = [
        spliced(Span(doc, line.term_start, line.term_end), cuts[doc.doc_id]).text
        for doc, _clauses, line in lines
    ]
    cased = by_case(terms, indented)
    paged = [bool(line.pages) for _doc, _clauses, line in lines]
    state = _Pass(printed_pages, cuts, cased, case_headings(terms, paged) if cased else set())
    _read_lines(docs, lines, state)
    return _printed_terms(state.claims, state.glued)


def _read_lines(
    docs: list[SourceDoc], lines: list[tuple[SourceDoc, list[Clause], IndexLine]], state: _Pass
) -> None:
    """Read every line in order; a letter heading between two lines ends the heading before."""
    letters = {doc.doc_id: letter_headings(doc.text) for doc in docs}
    previous = ("", 0)
    for position, (doc, clauses, line) in enumerate(lines):
        low = previous[1] if previous[0] == doc.doc_id else -1
        if any(low < offset < line.term_start for offset in letters[doc.doc_id]):
            state.current = None
        _line(doc, clauses, line, state, position)
        previous = (doc.doc_id, line.term_start)


def _printed_terms(claims: Claims, glued: set[int]) -> Claims:
    relations = [
        row
        for row in claims.relations
        if id(row.claim) not in glued
        and not inverted_name(row.subject.text)
        and not inverted_name(row.obj.text)
    ]
    aliases = [
        row
        for row in claims.aliases
        if not inverted_name(row.alias.text) and not inverted_name(row.owner.text)
    ]
    signed = {id(row.claim) for row in relations if row.claim}
    terms = [
        claim
        for claim in claims.terms
        if id(claim) not in glued
        and not inverted_name(claim.label.text)
        and (claim.locators or id(claim) in signed)
    ]
    return Claims(terms, aliases, relations)


def _line(
    doc: SourceDoc, clauses: list[Clause], line: IndexLine, state: _Pass, position: int
) -> None:
    clause = _clause_for(line, clauses)
    end = line.term_end
    if clause is not None and line.term_start < clause[3] < end:
        # A parenthetical see sits inside the heading; the heading ends where it opens.
        end = clause[3]
    leader = _LEADER.search(doc.text, line.term_start, end) or _BARE_RANGE.search(
        doc.text, line.term_start, end
    )
    if leader is not None:
        # A dot leader, or a page range printed with neither leader nor comma, ends the heading.
        end = leader.start()
    term = spliced(trimmed(doc, line.term_start, end, " \t\r\n,.;:"), state.cuts[doc.doc_id])
    if not is_label(unmarked(_ABBREVIATION.sub(r"\1", term.text))) or _wrapped(term.text):
        if _parent(doc, line, position, state) is None:
            # A heading cut off mid-line, or too long to be a term, names no term; its
            # sub-entries are still its own.
            _heading(doc, term, line, None, state)
            state.glued.add(id(state.current))
        return
    if inverted_name(term.text):
        # Keep an unindented name as a boundary so its sub-entries cannot attach elsewhere.
        if line.parent_start is None:
            _heading(doc, term, line, None, state)
        return
    parent = _parent(doc, line, position, state)
    if parent is None:
        _heading(doc, term, line, clause, state)
        return
    _subentry(term, line, parent, state)
    state.headings[(doc.doc_id, line.term_start, line.term_end)] = parent
    if clause is not None:
        _cross(doc, parent, Span(doc, line.term_start, max(clause[1], term.end)), clause, state)


def _wrapped(text: str) -> bool:
    stripped = text.rstrip()
    return stripped.endswith("-") or stripped.count("(") != stripped.count(")")


def _blank(doc: SourceDoc) -> tuple[str, list[Clause], tuple[Cut, ...]]:
    """The text with each entry on one line and each see clause turned to spaces, where each
    clause sits, and what a label leaves out where a word wraps."""
    text, cuts = joined(doc.text)
    chars = list(text)
    clauses: list[Clause] = []
    for offset, body in index_segments(text):
        match = _PAREN_CLAUSE.search(body) or _TAIL_CLAUSE.search(body)
        if match is None:
            continue
        for position in range(offset + match.start(), offset + match.end()):
            if chars[position] != "\n":
                chars[position] = " "
        start, end = offset + match.start("targets"), offset + match.end("targets")
        clauses.append(
            (offset, offset + len(body), start, end, bool(match["also"]), offset + match.start())
        )
    return "".join(chars), clauses, cuts


def _clause_for(line: IndexLine, clauses: list[Clause]) -> Found | None:
    for line_start, line_end, start, end, also, opens in clauses:
        if line_start <= line.term_start < line_end:
            return start, end, also, opens
    return None


def _targets(doc: SourceDoc, clause: Found, cuts: tuple[Cut, ...]) -> list[Span]:
    start, end, also, _opens = clause
    text = doc.text[start:end]
    if not also or ";" in text:
        pieces, cursor = [], start
        for match in re.finditer(";", text):
            pieces.append(trimmed(doc, cursor, start + match.start(), " \t\r\n.,;:"))
            cursor = start + match.end()
        pieces.append(trimmed(doc, cursor, end, " \t\r\n.,;:"))
        return [spliced(piece, cuts) for piece in pieces if piece.end > piece.start]
    return [spliced(item, cuts) for item in list_items(Span(doc, 0, len(doc.text)), start, end)]


def _parent(doc: SourceDoc, line: IndexLine, position: int, state: _Pass) -> TermClaim | None:
    """The heading this line sits under: its indent first, then case and order."""
    if line.parent_start is not None and line.parent_end is not None:
        for (doc_id, start, end), claim in state.headings.items():
            if doc_id == doc.doc_id and start <= line.parent_start and line.parent_end <= end:
                return claim
    if state.by_case and position not in state.heads:
        return state.current
    return None


def _heading(
    doc: SourceDoc,
    term: Span,
    line: IndexLine,
    clause: Found | None,
    state: _Pass,
) -> None:
    locators = _locators(doc, line, state.printed_pages, term.readable, "")
    whole = Span(doc, line.term_start, max([line.term_end, *(row.span.end for row in locators)]))
    if clause is not None and not clause[2] and not locators:
        # ``X, see Y``: X names Y and is not a heading of its own.
        for target in _targets(doc, clause, state.cuts[doc.doc_id]):
            state.claims.aliases.append(AliasClaim(term, target, "index-see"))
        return
    claim = TermClaim(term, "index", METHOD, entry=whole, locators=locators)
    if _GLUED.search(term.text):
        # ``Moment of Inertia definition of``: a layout engine joined the first sub-entry.
        state.glued.add(id(claim))
    state.claims.terms.append(claim)
    state.headings[(doc.doc_id, line.term_start, line.term_end)] = claim
    state.current = claim
    if clause is not None:
        _cross(doc, claim, Span(doc, line.term_start, max(clause[1], term.end)), clause, state)


def _cross(doc: SourceDoc, claim: TermClaim, statement: Span, clause: Found, state: _Pass) -> None:
    """``claim`` is related to every target the clause prints."""
    method = "index-see-also" if clause[2] else "index-see"
    for target in _targets(doc, clause, state.cuts[doc.doc_id]):
        state.claims.relations.append(
            RelationClaim("related", claim.label, target, statement, method, claim)
        )


def _subentry(term: Span, line: IndexLine, parent: TermClaim, state: _Pass) -> None:
    if term.tainted:
        # A sub-entry the reading left open names no locator a reader can trust.
        return
    label = term.readable
    heading = parent.label.readable
    parent.locators.extend(_locators(term.doc, line, state.printed_pages, heading, label))
    if concept_key(label) == concept_key(heading):
        return
    statement = Span(term.doc, line.term_start, term.end)
    state.claims.relations.append(
        RelationClaim("index-subentry", term, parent.label, statement, "index-sub-entry")
    )


def _locators(
    doc: SourceDoc,
    line: IndexLine,
    printed_pages: dict[str, PageTarget],
    heading: str,
    subentry: str,
) -> list[Locator]:
    found: list[Locator] = []
    for label in line.pages:
        if label.end <= label.start:
            continue
        page = printed_pages.get(label.printed)
        found.append(
            Locator(
                label.printed,
                page.pdf_page if page else None,
                Span(doc, label.start, label.end),
                heading,
                subentry,
                fitted=page.fitted if page else False,
            )
        )
    return found
