"""Glossary entries: a headword, a separator, and the printed definition.

An entry opens at the start of a block or a line as ``Term: definition`` or ``Term -- definition``
(an en or em dash too). Lines that open no entry continue the one before. A headword may carry
an alias in parentheses, ``Low Earth orbit (LEO)``. A definition that is only ``See X.`` makes the
headword an alias of X. Trailing ``Also called X.`` and ``See also X; Y.`` sentences are aliases
and cross-references and are not part of the definition. ``1. ... 2. ...`` are separate senses.
"""

import re

from book_ocr.contracts.markers import MARKER, MARKER_PREFIX_PATTERN
from book_ocr.knowledge.ontology.claims import (
    AliasClaim,
    Claims,
    RelationClaim,
    Span,
    TermClaim,
    trimmed,
    unmarked,
)
from book_ocr.knowledge.ontology.source import SourceDoc
from book_ocr.knowledge.ontology.terms import is_label

_LEAD = rf"(?:{MARKER_PREFIX_PATTERN}[^}}]*\}}\}}\s*)*"
# A marker token holds colons of its own, so a headword reads it as one piece.
_PIECE = rf"(?:{MARKER.pattern}|[^:\n])"
_ENTRY = re.compile(
    rf"{_LEAD}(?P<term>(?:{MARKER.pattern}|[^\W\d_]){_PIECE}{{0,96}}?)"
    r"\s*(?::|\s(?:--|\u2013|\u2014)\s)\s*(?P<body>\S)"
)
_PAREN = re.compile(r"^(?P<label>.+?)\s*\((?P<alias>[^()]+)\)$")
_SEE = re.compile(r"(?i)^see\s+(?!also\b)(?P<target>[^.;]+?)\.?$")
_SEE_ALSO = re.compile(r"(?i)^see\s+also\s+(?P<targets>.+?)\.?$")
_ALSO_CALLED = re.compile(r"(?i)^also\s+(?:called|known\s+as|termed)\s+(?P<targets>.+?)\.?$")
_SENSE = re.compile(r"(?:^|\s)(?:\((?P<a>\d)\)|(?P<b>\d)[.)])\s")
_SENTENCE = re.compile(r"[^.!?]+(?:[.!?]+|$)")
_LIST = re.compile(r"\s*(?:;|,\s*and\s+|,\s*or\s+|,|\s+and\s+|\s+or\s+)\s*")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s")
METHOD = "glossary-entry"


def glossary_claims(doc: SourceDoc) -> Claims:
    """Every entry of one glossary document."""
    claims = Claims()
    starts = _entry_starts(doc)
    for index, (start, match) in enumerate(starts):
        end = starts[index + 1][0] if index + 1 < len(starts) else _section_end(doc, start)
        _entry(doc, start, end, match, claims)
    return claims


def _entry_starts(doc: SourceDoc) -> list[tuple[int, re.Match[str]]]:
    found: list[tuple[int, re.Match[str]]] = []
    for start in _line_starts(doc):
        line_end = doc.text.find("\n", start)
        line = doc.text[start : len(doc.text) if line_end < 0 else line_end]
        if _HEADING.match(line):
            continue
        match = _ENTRY.match(doc.text, start, len(doc.text) if line_end < 0 else line_end)
        if match is not None and is_label(unmarked(_PAREN.sub(r"\g<label>", match["term"]))):
            found.append((start, match))
    return found


def _line_starts(doc: SourceDoc) -> list[int]:
    starts = {item.char_start for item in doc.fragments}
    starts.update(match.end() for match in re.finditer(r"\n", doc.text))
    return sorted(start for start in starts if start < len(doc.text))


def _section_end(doc: SourceDoc, start: int) -> int:
    heading = re.compile(r"\n\s{0,3}#{1,6}\s").search(doc.text, start)
    return heading.start() if heading is not None else len(doc.text)


def _entry(doc: SourceDoc, start: int, end: int, match: re.Match[str], claims: Claims) -> None:
    term = trimmed(doc, match.start("term"), match.end("term"))
    body = trimmed(doc, match.start("body"), end)
    label, alias = _headword(term)
    entry = Span(doc, start, body.end)
    see = _SEE.match(body.text)
    if see is not None:
        target = trimmed(doc, body.start + see.start("target"), body.start + see.end("target"))
        claims.aliases.append(AliasClaim(label, target, "glossary-see"))
        return
    definition, trailing = _split_trailing(body)
    senses = _senses(definition)
    for sense in senses:
        claim = TermClaim(label, "glossary", METHOD, definition=sense, entry=entry)
        claims.terms.append(claim)
        if alias is not None:
            claims.aliases.append(AliasClaim(alias, label, "glossary-parenthetical", claim))
        for sentence, kind in trailing:
            _trailing(sentence, kind, label, claim, claims)


def _headword(term: Span) -> tuple[Span, Span | None]:
    paren = _PAREN.match(term.text)
    if paren is None:
        return term, None
    doc = term.doc
    label = trimmed(doc, term.start + paren.start("label"), term.start + paren.end("label"))
    alias = trimmed(doc, term.start + paren.start("alias"), term.start + paren.end("alias"))
    if not is_label(unmarked(alias.text)):
        return term, None
    return label, alias


def _split_trailing(body: Span) -> tuple[Span, list[tuple[Span, str]]]:
    """The definition, and the cross-reference sentences that close the entry."""
    sentences = [
        trimmed(body.doc, body.start + match.start(), body.start + match.end())
        for match in _SENTENCE.finditer(body.text)
        if match.group().strip()
    ]
    trailing: list[tuple[Span, str]] = []
    while len(sentences) > 1:
        kind = _trailing_kind(sentences[-1].text)
        if kind is None:
            break
        trailing.insert(0, (sentences.pop(), kind))
    return trimmed(body.doc, body.start, sentences[-1].end), trailing


def _trailing_kind(text: str) -> str | None:
    if _SEE_ALSO.match(text):
        return "see-also"
    if _ALSO_CALLED.match(text):
        return "also-called"
    return None


def _senses(definition: Span) -> list[Span]:
    marks = list(_SENSE.finditer(definition.text))
    numbers = [int(match["a"] or match["b"]) for match in marks]
    if len(marks) < 2 or marks[0].start() != 0 or numbers != list(range(1, len(marks) + 1)):
        return [definition]
    doc, base = definition.doc, definition.start
    bounds = [base + match.end() for match in marks]
    ends = [base + match.start() for match in marks[1:]] + [definition.end]
    return [trimmed(doc, start, stop) for start, stop in zip(bounds, ends, strict=True)]


def _trailing(sentence: Span, kind: str, label: Span, claim: TermClaim, claims: Claims) -> None:
    pattern = _SEE_ALSO if kind == "see-also" else _ALSO_CALLED
    match = pattern.match(sentence.text)
    if match is None:
        return
    for target in list_items(sentence, match.start("targets"), match.end("targets")):
        if kind == "see-also":
            claims.relations.append(
                RelationClaim("related", label, target, sentence, "glossary-see-also", claim)
            )
        else:
            claims.aliases.append(AliasClaim(target, label, "glossary-also-called", claim))


def list_items(within: Span, start: int, end: int) -> list[Span]:
    """The items of a printed list ``A, B, and C`` inside ``within``, as their own spans."""
    doc, base = within.doc, within.start
    items: list[Span] = []
    cursor = start
    for match in _LIST.finditer(within.text, start, end):
        items.append(trimmed(doc, base + cursor, base + match.start(), " \t\r\n.,;:"))
        cursor = match.end()
    items.append(trimmed(doc, base + cursor, base + end, " \t\r\n.,;:"))
    return [item for item in items if item.end > item.start]
