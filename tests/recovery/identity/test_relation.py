"""The relation of two results: decided from shared ISBNs, agreeing fields, and anchors."""

from book_ocr.contracts.identity import (
    Bibliographic,
    Creator,
    DocumentIdentity,
    Evidence,
    FieldValue,
    IdentityScan,
    KeyToken,
    TextKey,
    identity_level,
)
from book_ocr.recovery.identity.relation import relate

EVIDENCE = [Evidence(pdf_page=2, quote="x")]
BOOK = frozenset(range(200))


def _value(normalized: str) -> FieldValue:
    return FieldValue(value=normalized, normalized=normalized, provenance="rule", evidence=EVIDENCE)


def _identity(
    source: str,
    *,
    title: str | None = "lunar relay",
    family: str | None = "Example",
    year: str | None = "2019",
    edition: str | None = None,
    isbn: str | None = None,
    tokens: tuple[int, ...] = (1, 2, 3, 4, 5, 6),
) -> DocumentIdentity:
    creators = (
        [Creator(name=family, family=family, role="author", provenance="rule", evidence=EVIDENCE)]
        if family
        else []
    )
    bib = Bibliographic(
        title=_value(title) if title else None,
        creators=creators,
        year=_value(year) if year else None,
        edition=_value(edition) if edition else None,
        isbns=[_value(isbn)] if isbn else [],
        primary_isbn=isbn,
        language="en",
    )
    key = TextKey(
        shingle_words=5,
        sample_rate=64,
        words=9000,
        anchors=100,
        tokens=[KeyToken(token=f"{n:08x}", passage="p", pdf_page=9) for n in tokens],
    )
    sha = source * 64
    return DocumentIdentity(
        run_id=f"run-{source}",
        source_sha256=sha,
        citation="c",
        level=identity_level(bib, key),
        folder_name="f",
        bibliographic=bib,
        text_key=key,
        scan=IdentityScan(
            source_sha256=sha, checksum=sha[:8], merged=False, pdf_pages=40, repeated_pages=0
        ),
    )


def _kind(
    left: DocumentIdentity,
    right: DocumentIdentity,
    left_anchors: frozenset[int] = BOOK,
    right_anchors: frozenset[int] = BOOK,
) -> str:
    return relate(left, right, left_anchors, right_anchors).kind


def test_one_source_is_the_same_scan() -> None:
    assert _kind(_identity("a"), _identity("a")) == "same-scan"


def test_a_shared_isbn_is_the_same_edition_unless_the_text_is_disjoint() -> None:
    a, b = _identity("a", isbn="9781234567897"), _identity("b", isbn="9781234567897")
    relation = relate(a, b, BOOK, frozenset(range(100, 300)))
    assert relation.kind == "same-edition" and relation.shared_isbns == ("9781234567897",)
    assert _kind(a, b, BOOK, frozenset(range(1000, 1200))) == "conflict"


def test_overlapping_text_without_front_matter_is_the_same_text() -> None:
    full = _identity("a", isbn="9781234567897")
    bare = _identity("b", family=None, year=None)
    relation = relate(bare, full, frozenset(range(10, 200)), BOOK)
    assert (relation.kind, relation.overlap.jaccard) == ("same-text", 0.95)


def test_agreeing_title_creator_and_year_over_the_same_text_is_the_same_edition() -> None:
    assert _kind(_identity("a"), _identity("b")) == "same-edition"
    assert _kind(_identity("a", edition="2"), _identity("b")) == "same-text"


def test_a_chapter_is_part_of_its_book() -> None:
    chapter = frozenset(range(40, 90))
    assert _kind(_identity("a", title="orbits"), _identity("b"), chapter, BOOK) == "part-of"
    assert _kind(_identity("b"), _identity("a", title="orbits"), BOOK, chapter) == "contains"


def test_two_bindings_over_one_text_name_their_difference() -> None:
    a, b = _identity("a", isbn="9781234567897"), _identity("b", isbn="9780306406157")
    relation = relate(a, b, BOOK, BOOK)
    assert relation.kind == "same-text" and "ISBN" in relation.reason


def test_a_revised_text_under_one_title_and_creator_is_another_edition() -> None:
    first = _identity("a", edition="1", year="2015")
    second = _identity("b", edition="2", year="2019")
    relation = relate(first, second, BOOK, frozenset(range(150, 400)))
    assert relation.kind == "other-edition" and "year" in relation.reason
    # A differing printed year names another edition even over the very same text.
    assert _kind(first, second, BOOK, BOOK) == "other-edition"


def test_disjoint_text_with_no_shared_field_is_unrelated_and_thin_evidence_is_uncertain() -> None:
    other = _identity("b", title="sea charts", family="Sample", tokens=(7, 8, 9, 10, 11, 12))
    assert _kind(_identity("a"), other, BOOK, frozenset(range(500, 700))) == "unrelated"
    assert _kind(_identity("a"), other, frozenset({1}), frozenset({2})) == "uncertain"
