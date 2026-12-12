"""The citation, the extended name, and the vault folder name."""

from book_ocr.contracts.identity import (
    Bibliographic,
    Creator,
    CreatorRole,
    Evidence,
    FieldValue,
    KeyToken,
    TextKey,
)
from book_ocr.recovery.identity.cite import citation, extended_name, folder_name, ordinal

EVIDENCE = [Evidence(pdf_page=3, quote="x")]
KEY = TextKey(
    shingle_words=5,
    sample_rate=64,
    words=5000,
    anchors=80,
    tokens=[
        KeyToken(token=f"{n:08x}", passage="a b c d e", pdf_page=9)
        for n in (10, 11, 12, 13, 14, 15)
    ],
)
NO_KEY = TextKey(shingle_words=5, sample_rate=64, words=40, anchors=1)


def _value(text: str, normalized: str | None = None) -> FieldValue:
    return FieldValue(
        value=text, normalized=normalized or text.casefold(), provenance="rule", evidence=EVIDENCE
    )


def _person(name: str, family: str, given: str, role: CreatorRole = "author") -> Creator:
    return Creator(
        name=name, family=family, given=given, role=role, provenance="rule", evidence=EVIDENCE
    )


def _bib(**fields: object) -> Bibliographic:
    return Bibliographic(language="en", **fields)  # type: ignore[arg-type]


FULL = _bib(
    title=_value("Lunar Relay Station Design"),
    subtitle=_value("A Field Guide"),
    creators=[
        _person("Ada Example", "Example", "Ada", "editor"),
        _person("Ben Sample", "Sample", "Ben", "editor"),
    ],
    edition=_value("Second edition", "2"),
    year=_value("2019"),
    publisher=_value("Orbit House"),
    isbns=[_value("978-1-23456-789-7", "9781234567897")],
    primary_isbn="9781234567897",
)


def test_a_full_citation_names_editors_year_title_edition_publisher_and_isbn() -> None:
    assert citation(FULL, KEY, "", "5e1c09ab") == (
        "Example, A., & Sample, B. (Eds.). (2019). Lunar Relay Station Design: A Field Guide "
        "(2nd ed.). Orbit House. ISBN 9781234567897."
    )


def test_three_creators_become_et_al_and_one_author_stands_alone() -> None:
    many = FULL.model_copy(
        update={
            "creators": [
                _person("James R. Example", "Example", "James R."),
                _person("Ben Sample", "Sample", "Ben"),
                _person("Cy Third", "Third", "Cy"),
            ]
        }
    )
    assert citation(many, KEY, "", "x").startswith("Example, J. R., et al. (2019). Lunar")
    one = FULL.model_copy(update={"creators": [_person("Jean-Paul Auteur", "Auteur", "Jean-Paul")]})
    assert citation(one, KEY, "", "x").startswith("Auteur, J.-P. (2019). Lunar")


def test_a_thin_citation_closes_with_the_text_key() -> None:
    thin = _bib(title=_value("Lunar Relay Station Design"))
    assert citation(thin, KEY, "", "x") == (
        "Lunar Relay Station Design. "
        "[text key 0000000a 0000000b 0000000c 0000000d 0000000e 0000000f]."
    )
    undated = _bib(title=_value("Lunar"), creators=[_person("Ada Example", "Example", "Ada")])
    assert citation(undated, KEY, "", "x").startswith("Example, A. (n.d.). Lunar. [text key")


def test_untitled_book_stands_in_the_titles_place_and_keeps_the_edition() -> None:
    # A colophon names the year, edition, publisher, and ISBN of a scan that lacks its title page.
    colophon = FULL.model_copy(update={"title": None, "subtitle": None, "creators": []})
    assert citation(colophon, KEY, "", "x") == (
        "Untitled book (2nd ed.). (2019). Orbit House. ISBN 9781234567897."
    )
    authored = FULL.model_copy(update={"title": None, "subtitle": None, "edition": None})
    assert citation(authored, KEY, "", "x") == (
        "Example, A., & Sample, B. (Eds.). (2019). Untitled book. Orbit House. ISBN 9781234567897."
    )


def test_unidentified_text_is_cited_by_language_heading_and_key_or_scan() -> None:
    bare = _bib()
    assert citation(bare, KEY, "Orbit Design", "5e1c09ab") == (
        'Unidentified English text, from "Orbit Design" '
        "[text key 0000000a 0000000b 0000000c 0000000d 0000000e 0000000f]."
    )
    short = Bibliographic(language="und")
    assert citation(short, NO_KEY, "", "5e1c09ab") == "Unidentified text [scan 5e1c09ab]."


def test_names_keep_their_script_and_an_uncased_name_stays_whole() -> None:
    cyrillic = _bib(
        title=_value(
            "\u041e\u0441\u043d\u043e\u0432\u0438 \u043a\u043e\u0441\u043c\u0456\u0447\u043d\u043e\u0457 \u0442\u0435\u0445\u043d\u0456\u043a\u0438"
        ),
        creators=[
            _person(
                "\u041f. \u0406. \u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e",
                "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e",
                "\u041f. \u0406.",
            )
        ],
        year=_value("2015"),
    )
    assert (
        citation(cyrillic, KEY, "", "x")
        == "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e, \u041f. \u0406. (2015). \u041e\u0441\u043d\u043e\u0432\u0438 \u043a\u043e\u0441\u043c\u0456\u0447\u043d\u043e\u0457 \u0442\u0435\u0445\u043d\u0456\u043a\u0438."
    )
    han = _bib(
        title=_value("\u5b87\u5b99\u4efb\u52a1"),
        creators=[_person("\u738b\u5c0f\u660e", "\u738b\u5c0f\u660e", "")],
        year=_value("2020"),
    )
    assert citation(han, KEY, "", "x") == "\u738b\u5c0f\u660e. (2020). \u5b87\u5b99\u4efb\u52a1."


def test_ordinals() -> None:
    assert [ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 101)] == [
        "1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "101st"
    ]  # fmt: skip


def test_the_extended_name_adds_the_document_name_part_and_pages() -> None:
    cited = "Example, A. (2019). Lunar."
    assert extended_name("3.2 Orbit Design", cited, ("85", "112"), (101, 128)) == (
        "3.2 Orbit Design. In: Example, A. (2019). Lunar. Pages 85-112 (PDF 101-128)."
    )
    assert extended_name("Index", cited, (None, None), (300, 300), part=(2, 3)) == (
        "Index (part 2 of 3). In: Example, A. (2019). Lunar. PDF page 300."
    )
    assert extended_name("Preface", cited, ("ix", "ix"), (9, 9)).endswith("Page ix (PDF 9).")


def test_folder_names_come_from_the_citation_or_the_pdf_name_and_checksum() -> None:
    assert folder_name(FULL, "scan.pdf", "5e1c09ab") == (
        "lunar-relay-station-design-ed2-example-2019"
    )
    cyrillic = _bib(
        title=_value(
            "\u041e\u0441\u043d\u043e\u0432\u0438 \u043a\u043e\u0441\u043c\u0456\u0447\u043d\u043e\u0457 \u0442\u0435\u0445\u043d\u0456\u043a\u0438"
        ),
        creators=[
            _person(
                "\u041f. \u0406. \u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e",
                "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e",
                "\u041f. \u0406.",
            )
        ],
        year=_value("2015"),
    )
    assert folder_name(cyrillic, "x.pdf", "5e1c09ab") == "osnovi-kosmichnoi-tekhniki-ivanenko-2015"
    assert folder_name(_bib(), "My Scan (2).PDF", "5e1c09ab") == "my-scan-2-5e1c09ab"
