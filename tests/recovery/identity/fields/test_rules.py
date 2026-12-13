"""Reading bibliographic fields: ISBNs, years, editions, structured records, and names."""

import pytest

from book_ocr.recovery.identity.fields.dates import edition_number, read_dates
from book_ocr.recovery.identity.fields.isbd import parse_record
from book_ocr.recovery.identity.fields.isbn import read_isbns, to_isbn13
from book_ocr.recovery.identity.fields.names import names_editors, split_name, split_names
from book_ocr.recovery.identity.fields.titlepage import find_title_page
from tests.recovery.identity.blocks import page

ISBN = "9781234567897"


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("978-1-23456-789-7", ISBN),
        ("978 1 23456 789 7", ISBN),
        ("0-306-40615-2", "9780306406157"),
        ("080442957X", "9780804429573"),
        ("978-1-23456-789-6", None),
        ("0-306-40615-3", None),
    ],
)
def test_an_isbn_is_converted_to_13_digits_and_a_bad_checksum_is_none(
    printed: str, expected: str | None
) -> None:
    assert to_isbn13(printed) == expected


def test_isbns_are_read_with_their_page_and_a_misread_one_is_rejected() -> None:
    pages = [
        page(3, ("body", "Copyright (c) 2019. ISBN 978-0-306-40615-7 (hbk)", 20)),
        page(4, ("body", "ISBN 978 1 23456 789 7  ISBN 978-1-23456-780-7", 20)),
        page(40, ("body", "9781234567897", 20), front=False),
    ]
    read = read_isbns(pages, copyright_pages={3})

    assert [value.normalized for value in read.values] == ["9780306406157", ISBN]
    assert read.primary == "9780306406157"  # on the copyright page, though not the smallest
    isbn = next(value for value in read.values if value.normalized == ISBN)
    assert [evidence.pdf_page for evidence in isbn.evidence] == [4, 40]
    (rejected,) = read.rejected
    assert rejected.value == "978-1-23456-780-7" and rejected.evidence[0].pdf_page == 4
    assert "checksum" in rejected.reason


@pytest.mark.parametrize(
    ("statement", "number"),
    [
        ("Second Edition", 2),
        ("3rd ed.", 3),
        (
            "2-\u0433\u0435 \u0432\u0438\u0434\u0430\u043d\u043d\u044f, \u043f\u0435\u0440\u0435\u0440\u043e\u0431\u043b\u0435\u043d\u0435",
            2,
        ),
        ("\u0422\u0440\u0435\u0442\u0454 \u0432\u0438\u0434\u0430\u043d\u043d\u044f", 3),
        ("3-\u0435 \u0438\u0437\u0434\u0430\u043d\u0438\u0435", 3),
        ("2. Auflage", 2),
        ("Zweite Auflage", 2),
        ("2e \u00e9dition", 2),
        ("segunda edici\u00f3n", 2),
        ("seconda edizione", 2),
        ("wydanie drugie", 2),
        ("2a edi\u00e7\u00e3o", 2),
        ("A Field Guide", None),
    ],
)
def test_edition_statements_in_nine_languages(statement: str, number: int | None) -> None:
    assert edition_number(statement) == number


def test_the_year_is_the_latest_copyright_year_on_the_copyright_page() -> None:
    pages = [
        page(2, ("body", "Printed in 2021. First published 1999.", 20)),
        page(
            3, ("body", "\u00a9 2015, 2019 Orbit House. All rights reserved.\nSecond edition", 20)
        ),
        page(5, ("body", "Copyright 3020", 20)),
    ]
    dates = read_dates(pages)

    assert dates.copyright_pages == {3, 5}
    assert dates.year is not None and dates.year.normalized == "2019"
    assert dates.year.evidence[0].pdf_page == 3
    assert dates.edition is not None and dates.edition.normalized == "2"


def test_a_cip_title_area_gives_title_subtitle_and_editors() -> None:
    record_page = page(
        3,
        (
            "body",
            "Lunar relay station design : a field guide / edited by Ada Example, Ben Sample.",
            20,
        ),
    )
    record = parse_record(record_page, record_page.blocks[0])

    assert record is not None
    assert (record.title, record.subtitle) == ("Lunar relay station design", "a field guide")
    assert names_editors(record.responsibility)
    assert split_names(record.responsibility) == ["Ada Example", "Ben Sample"]


def test_a_contributor_biography_with_a_slash_is_no_record() -> None:
    bio = page(
        10,
        (
            "body",
            "Ada Example. Senior Engineer, Orbit Works / Relay Laboratory (ORL), Lunar City. "
            "MS (Physics), Example University. Chapter 3.2 -- Power.",
            20,
        ),
    )

    assert parse_record(bio, bio.blocks[0]) is None


def test_a_wrapped_affiliation_is_no_record() -> None:
    bio = page(10, ("body", "Example University / Navigation Institute (EU/", 20))

    assert parse_record(bio, bio.blocks[0]) is None


def test_large_ocr_lines_before_an_editor_credit_can_supply_the_title() -> None:
    leaf = page(
        1,
        ("body", "Orbit Tracking Methods:", 45),
        ("body", "A Field Guide", 32),
        ("body", "Edited by", 14),
        ("body", "Ada Example", 18),
        ("body", "X", 60),
        ("body", "Orbit Press", 16),
    )

    found = find_title_page([leaf], set())

    assert found is not None
    assert (found.title, found.subtitle) == ("Orbit Tracking Methods", "A Field Guide")
    assert [(name, editor) for name, editor, _ in found.names] == [("Ada Example", True)]


def test_matching_title_leaf_supplies_the_editors_and_publisher() -> None:
    cover = page(
        1,
        ("heading", "Orbit Tracking Methods: A Field Guide", 45),
        ("body", "Edited by:", 14),
        ("body", "Ada Example\nInstitute of Navigation", 14),
        ("body", "Ben Sample Agency", 14),
    )
    title_leaf = page(
        4,
        ("heading", "Orbit Tracking Methods: A Field Guide", 31),
        ("body", "Edited by", 12),
        ("body", "Ada Example\nResearch Navigation Center", 15),
        ("body", "Ben Sample\nAgency", 15),
        ("body", "Cleo Fixture\nGrid Laboratory", 15),
        ("body", "Applied Engineering Library\nPublished by", 16),
        ("body", "Orbit Press", 16),
    )
    other = page(
        5,
        ("heading", "Orbit Tracking Methods: Workbook", 41),
        ("body", "Workbook Press", 14),
    )

    found = find_title_page([cover, title_leaf, other], set())

    assert found is not None and found.page == title_leaf
    assert found.publisher is not None and found.publisher[0] == "Orbit Press"
    assert [(name, editor) for name, editor, _ in found.names] == [
        ("Ada Example", True),
        ("Ben Sample", True),
        ("Cleo Fixture", True),
    ]


def test_an_edition_named_in_running_prose_is_no_edition_statement() -> None:
    preface = (
        "This handbook keeps the definition of relay design that was introduced in the first "
        "edition of an earlier handbook, to set it apart from station operations and planning."
    )
    pages = [page(15, ("body", preface, 20)), page(3, ("body", "Second edition", 20))]

    dates = read_dates(pages)

    assert dates.edition is not None and dates.edition.normalized == "2"
    assert dates.edition.evidence[0].pdf_page == 3
    assert read_dates(pages[:1]).edition is None


def test_a_wrapped_preface_reference_to_an_earlier_book_is_no_edition_statement() -> None:
    preface = page(15, ("body", "first edition of Relay Notes to distinguish the two subjects", 20))

    assert read_dates([preface]).edition is None


def test_a_ukrainian_description_gives_heading_edition_publisher_and_year() -> None:
    text = (
        "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e \u041f. \u0406. \u041e\u0441\u043d\u043e\u0432\u0438 \u043a\u043e\u0441\u043c\u0456\u0447\u043d\u043e\u0457 \u0442\u0435\u0445\u043d\u0456\u043a\u0438 : \u043d\u0430\u0432\u0447. \u043f\u043e\u0441\u0456\u0431. / \u041f. \u0406. \u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e, "
        "\u041e. \u0421. \u041f\u0435\u0442\u0440\u0435\u043d\u043a\u043e. \u2013 2-\u0433\u0435 \u0432\u0438\u0434., \u043f\u0435\u0440\u0435\u0440\u043e\u0431. \u2013 \u041a\u0438\u0457\u0432 : \u041d\u0430\u0443\u043a. \u0434\u0443\u043c\u043a\u0430, 2015. \u2013 500 \u0441."
    )
    record_page = page(4, ("body", text, 20))
    record = parse_record(record_page, record_page.blocks[0])

    assert record is not None
    assert (
        record.title
        == "\u041e\u0441\u043d\u043e\u0432\u0438 \u043a\u043e\u0441\u043c\u0456\u0447\u043d\u043e\u0457 \u0442\u0435\u0445\u043d\u0456\u043a\u0438"
    )
    assert record.heading == "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e \u041f. \u0406."
    assert (record.edition, record.publisher, record.year) == (
        2,
        "\u041d\u0430\u0443\u043a. \u0434\u0443\u043c\u043a\u0430",
        2015,
    )


@pytest.mark.parametrize(
    ("name", "family", "given"),
    [
        ("James R. Example", "Example", "James R."),
        ("Example, James R.", "Example", "James R."),
        (
            "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e \u041f. \u0406.",
            "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e",
            "\u041f. \u0406.",
        ),
        (
            "\u041f. \u0406. \u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e",
            "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e",
            "\u041f. \u0406.",
        ),
        ("Ada Example Jr.", "Example", "Ada"),
        ("\u738b\u5c0f\u660e", "\u738b\u5c0f\u660e", ""),
    ],
)
def test_family_names_in_both_orders_and_scripts(name: str, family: str, given: str) -> None:
    assert split_name(name) == (family, given)
