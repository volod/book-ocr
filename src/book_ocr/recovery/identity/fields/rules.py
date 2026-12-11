"""The rule-based reading of the bibliographic fields, and the precedence between sources.

Title: a confirmed title page, else a structured record, else the running-header title.
Creators: a structured record's responsibility statement, else its main heading, else the name
lines of an accepted title page. Year and edition: the copyright page, else a structured
record. Publisher: a structured record, else the title page, else the copyright page.
"""

from dataclasses import dataclass

from book_ocr.contracts.identity import (
    Bibliographic,
    Creator,
    Evidence,
    FieldValue,
    RejectedCandidate,
)
from book_ocr.contracts.structure import DocumentStructure
from book_ocr.recovery.identity.fields.dates import read_dates
from book_ocr.recovery.identity.fields.headers import header_texts, header_title
from book_ocr.recovery.identity.fields.isbd import StructuredRecord, find_records
from book_ocr.recovery.identity.fields.isbn import read_isbns
from book_ocr.recovery.identity.fields.names import names_editors, split_name, split_names
from book_ocr.recovery.identity.fields.pages import FieldPage
from book_ocr.recovery.identity.fields.titlepage import (
    TitlePage,
    confirmed,
    find_title_page,
    publisher_line,
    publisher_name,
)
from book_ocr.recovery.identity.words import words

UNKNOWN_LANGUAGE = "und"


@dataclass(frozen=True, slots=True)
class RuleFields:
    bibliographic: Bibliographic
    rejected: list[RejectedCandidate]


def rule_fields(pages: list[FieldPage], structure: DocumentStructure) -> RuleFields:
    """Every field the rules can read from the candidate pages and the structure."""
    dates = read_dates(pages)
    isbns = read_isbns(pages, dates.copyright_pages)
    records = find_records(pages)
    record = records[0] if records else None
    title_page = find_title_page(pages, set(structure.contents_pages))
    rejected = list(isbns.rejected)
    accepted = None
    if title_page is not None and title_page.title:
        if confirmed(title_page.title, pages, title_page.page.pdf_page, header_texts(structure)):
            accepted = title_page
        else:
            rejected.append(
                RejectedCandidate(
                    field="title",
                    value=title_page.title,
                    reason="not confirmed: no other page, running header, or record repeats it",
                    evidence=[title_page.page.evidence(title_page.title, title_page.title_block)],
                )
            )
    title, subtitle = _title(accepted, record, structure)
    year = dates.year or _record_value(record, str(record.year) if record and record.year else "")
    edition = dates.edition
    if edition is None and record is not None and record.edition is not None:
        edition = _record_field(record, record.edition_text, str(record.edition))
    bib = Bibliographic(
        title=title,
        subtitle=subtitle,
        creators=_creators(record, accepted),
        edition=edition,
        year=year,
        publisher=_publisher(record, accepted, pages, dates.copyright_pages),
        isbns=isbns.values,
        primary_isbn=isbns.primary,
        language=UNKNOWN_LANGUAGE,
    )
    return RuleFields(bib, rejected)


def _title(
    accepted: TitlePage | None, record: StructuredRecord | None, structure: DocumentStructure
) -> tuple[FieldValue | None, FieldValue | None]:
    if accepted is not None:
        printed = accepted.title
        if record is not None and printed.isupper() and _same(record.title, printed):
            printed = record.title
        title = _value(printed, accepted.page.evidence(accepted.title, accepted.title_block))
        subtitle = _value(accepted.subtitle, accepted.page.evidence(accepted.subtitle))
        return title, subtitle
    if record is not None:
        return _record_field(record, record.title), _record_field(record, record.subtitle)
    header = header_title(structure)
    if header is None:
        return None, None
    evidence = Evidence(pdf_page=header.pdf_page, block_id=header.block_id, quote=header.text)
    return _value(header.text, evidence), None


def _creators(record: StructuredRecord | None, accepted: TitlePage | None) -> list[Creator]:
    if record is not None and record.responsibility:
        editors = names_editors(record.responsibility)
        names = split_names(record.responsibility)
        evidence = record.page.evidence(record.responsibility, record.block)
        found = [_person(name, editors, evidence) for name in names if _is_name(name)]
        if found:
            return found
    if record is not None and record.heading:
        return [_person(record.heading, False, record.page.evidence(record.heading, record.block))]
    if accepted is None:
        return []
    return [
        _person(name, editors, accepted.page.evidence(name, block))
        for name, editors, block in accepted.names
    ]


def _publisher(
    record: StructuredRecord | None,
    accepted: TitlePage | None,
    pages: list[FieldPage],
    copyright_pages: set[int],
) -> FieldValue | None:
    if record is not None and record.publisher:
        return _record_field(record, record.publisher)
    if accepted is not None and accepted.publisher is not None:
        line, block = accepted.publisher
        return _value(line, accepted.page.evidence(line, block))
    for page in pages:
        if page.pdf_page in copyright_pages:
            found = publisher_line(page)
            if found is not None:
                name = publisher_name(found[0])
                return _value(name, page.evidence(name, found[1]))
    return None


def _person(name: str, editor: bool, evidence: Evidence) -> Creator:
    family, given = split_name(name)
    return Creator(
        name=name,
        family=family,
        given=given,
        role="editor" if editor else "author",
        provenance="rule",
        evidence=[evidence],
    )


def _is_name(text: str) -> bool:
    return 1 <= len(text.split()) <= 5 and not any(char.isdigit() for char in text)


def _same(a: str, b: str) -> bool:
    return words(a) == words(b)


def _value(text: str, evidence: Evidence, normalized: str | None = None) -> FieldValue | None:
    text = " ".join(text.split())
    if not text:
        return None
    norm = normalized or " ".join(words(text)) or text
    return FieldValue(value=text, normalized=norm, provenance="rule", evidence=[evidence])


def _record_field(
    record: StructuredRecord, text: str, normalized: str | None = None
) -> FieldValue | None:
    return _value(text, record.page.evidence(text, record.block), normalized)


def _record_value(record: StructuredRecord | None, text: str) -> FieldValue | None:
    if record is None or not text:
        return None
    return _record_field(record, text, text)
