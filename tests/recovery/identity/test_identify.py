"""Identifying recovered results end to end: synthetic scans with planted front matter."""

from dataclasses import replace
from itertools import combinations
from pathlib import Path

import pytest

from book_ocr.recovery.document.structure.io import read_structure, structure_path
from book_ocr.recovery.identity.adopt import adopt_fields
from book_ocr.recovery.identity.cite import extended_name
from book_ocr.recovery.identity.constants import KEY_TOKENS
from book_ocr.recovery.identity.fields.pages import candidate_pages
from book_ocr.recovery.identity.identify import identify_run
from book_ocr.recovery.identity.match import load_identity, match_results
from book_ocr.recovery.identity.record import anchors_path, identity_path, read_identity
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.testing.identity_book import (
    chapter_pages,
    cyrillic_book,
    han_book,
    latin_book,
    layout,
    recover_book,
)

BOOK = latin_book()
# Without its front matter, misreading 5% of words, and citing another book's ISBN in a note.
WORN = latin_book(misread=0.05, notes={15: "Further reading: ISBN 978-3-16-148410-0."})
SECOND = latin_book(edition="Third edition", year="2023", isbn="978-3-16-148410-0", changed_every=5)
EXTENDED = latin_book(body_pages=33)
MISREAD_ISBN = latin_book(isbn="978-1-23456-780-7")
BOOKS = {
    0: MISREAD_ISBN,
    1: BOOK,
    2: WORN,
    3: SECOND,
    4: cyrillic_book(),
    5: han_book(),
    6: EXTENDED,
}
CITATION = (
    "Example, A., & Sample, B. (Eds.). (2019). Lunar Relay Station Design: A Field Guide "
    "(2nd ed.). Orbit House Press. ISBN 9781234567897."
)


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("identity")
    scans = {
        "full": (1, layout(BOOK)),
        "repeat": (1, layout(BOOK, repeat=(5, 12))),
        "bare": (2, layout(WORN, front=False)),
        "chapter": (1, chapter_pages(BOOK, 11, 25)),
        "extended": (6, layout(EXTENDED)),
        "misread-isbn": (0, layout(MISREAD_ISBN)),
        "second": (3, layout(SECOND)),
        "cyrillic": (4, layout(BOOKS[4])),
        "han": (5, layout(BOOKS[5])),
    }
    return {
        name: recover_book(root, name, BOOKS, book, pages) for name, (book, pages) in scans.items()
    }


def test_a_complete_scan_is_cited_by_its_front_matter_with_evidence(runs: dict[str, Path]) -> None:
    found = identify_run(runs["full"])
    identity = found.identity

    assert identity.citation == CITATION
    assert identity.level == "isbn"
    assert identity.folder_name == "lunar-relay-station-design-ed2-example-2019"
    assert identity.rejected == []
    bib = identity.bibliographic
    assert [c.role for c in bib.creators] == ["editor", "editor"]
    assert bib.isbns[0].evidence[0].pdf_page == 2
    assert bib.title is not None and bib.title.evidence[0].pdf_page == 1
    assert len(identity.text_key.tokens) == KEY_TOKENS
    assert all(token.passage and token.printed for token in identity.text_key.tokens)
    written = identity_path(runs["full"]).read_bytes()
    assert anchors_path(runs["full"]).is_file()
    assert found.changed and not identify_run(runs["full"]).changed
    assert identity_path(runs["full"]).read_bytes() == written


def test_a_false_arabic_folio_in_the_contents_preserves_the_rest_of_the_front_matter(
    runs: dict[str, Path],
) -> None:
    loaded = load_book(runs["full"])
    pages = list(loaded.structure.pages)
    pages[1] = pages[1].model_copy(
        update={"printed": "19", "scheme": "arabic", "status": "observed"}
    )
    structure = loaded.structure.model_copy(update={"pages": pages, "contents_pages": [2]})

    front, _ = candidate_pages(replace(loaded, structure=structure))

    assert front == {1, 2, 3}


def test_an_interior_pdf_selection_is_neither_front_matter_nor_back_cover(
    runs: dict[str, Path],
) -> None:
    loaded = load_book(runs["full"])
    pages = [
        page.model_copy(update={"pdf_page": page.pdf_page + 50}) for page in loaded.structure.pages
    ]
    structure = loaded.structure.model_copy(update={"pages": pages})
    source = loaded.config.source.model_copy(update={"page_count": 200})
    config = loaded.config.model_copy(update={"source": source})

    assert candidate_pages(replace(loaded, config=config, structure=structure)) == (set(), set())


def test_a_chapter_extended_name_joins_its_heading_the_citation_and_its_pages(
    runs: dict[str, Path],
) -> None:
    identity = identify_run(runs["full"]).identity
    chapter = read_structure(structure_path(runs["full"])).hierarchy.children[1]
    name = extended_name(
        f"{chapter.number} {chapter.title}",
        identity.citation,
        (chapter.printed_start, chapter.printed_end),
        (chapter.pdf_start, chapter.pdf_end),
    )

    assert name == f"2 Thrust. In: {CITATION} Pages 11-20 (PDF 14-23)."


def test_a_repeated_page_changes_neither_the_anchors_nor_the_citation(
    runs: dict[str, Path],
) -> None:
    full, repeat = identify_run(runs["full"]), identify_run(runs["repeat"])

    assert repeat.identity.scan.repeated_pages == 2
    assert repeat.anchors.anchors == full.anchors.anchors
    assert repeat.identity.citation == full.identity.citation


@pytest.mark.parametrize(
    ("name", "citation", "folder"),
    [
        (
            "cyrillic",
            "\u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e, \u041f. (2015). "
            "\u041e\u0441\u043d\u043e\u0432\u0438 \u0442\u0435\u0445\u043d\u0456\u043a\u0438: "
            "\u041f\u043e\u0441\u0456\u0431\u043d\u0438\u043a (2nd ed.). "
            "\u0412\u0438\u0434\u0430\u0432\u043d\u0438\u0446\u0442\u0432\u043e "
            "\u041e\u0440\u0431\u0456\u0442\u0430. ISBN 9780306406157.",
            "osnovi-tekhniki-ed2-ivanenko-2015",
        ),
        (
            "han",
            "\u738b\u5c0f\u660e. (2020). \u592a\u7a7a\u4e2d\u7ee7\u7ad9\u8bbe\u8ba1: "
            "\u5b9e\u7528\u6307\u5357. \u8f68\u9053\u51fa\u7248\u793e Press. "
            "ISBN 9780804429573.",
            "tai-kong-zhong-ji-zhan-she-ji-wang-xiao-ming-2020",
        ),
    ],
)
def test_books_in_other_scripts_are_cited_in_their_own_script(
    runs: dict[str, Path], name: str, citation: str, folder: str
) -> None:
    identity = identify_run(runs[name]).identity

    assert (identity.citation, identity.folder_name) == (citation, folder)


def test_a_misread_isbn_is_rejected_and_recorded(runs: dict[str, Path]) -> None:
    identity = identify_run(runs["misread-isbn"]).identity

    assert identity.level == "title"
    assert identity.citation == CITATION.removesuffix(" ISBN 9781234567897.")
    (rejected,) = identity.rejected
    assert (rejected.field, rejected.value) == ("isbn", "978-1-23456-780-7")
    assert rejected.evidence[0].pdf_page == 2


def test_an_isbn_cited_in_the_body_is_never_read(runs: dict[str, Path]) -> None:
    identity = identify_run(runs["bare"]).identity

    assert identity.bibliographic.isbns == []
    assert identity.rejected == []


def test_every_pair_matches_the_planted_relation(runs: dict[str, Path]) -> None:
    # All variants with front matter, even the one with a misread ISBN, identify the same edition.
    edition = ("full", "repeat", "extended", "misread-isbn")
    names = (*edition, "bare", "chapter", "second", "cyrillic", "han")
    expected = {
        **dict.fromkeys(combinations(edition, 2), "same-edition"),
        **dict.fromkeys(((name, "second") for name in edition), "other-edition"),
        **dict.fromkeys(((name, "bare") for name in edition), "same-text"),
        **dict.fromkeys(((name, "chapter") for name in (*edition, "bare")), "contains"),
        **dict.fromkeys(((name, "cyrillic") for name in names[:-2]), "unrelated"),
        **dict.fromkeys(((name, "han") for name in names[:-1]), "unrelated"),
        ("chapter", "second"): "part-of",
        # The bare scan has no edition evidence. Even the second edition overlaps its text.
        ("bare", "second"): "same-text",
    }
    labels = {run: name for name, run in runs.items()}
    pairs = match_results([runs[name] for name in names])
    actual = {
        (labels[pair.left.run_dir], labels[pair.right.run_dir]): pair.relation for pair in pairs
    }

    assert len(pairs) == len(expected) == 36
    assert {names: relation.kind for names, relation in actual.items()} == expected


def test_a_second_edition_shares_most_text_but_reads_as_another_edition(
    runs: dict[str, Path],
) -> None:
    (pair,) = match_results([runs["second"], runs["full"]])

    assert pair.relation.overlap.jaccard is not None
    assert pair.relation.overlap.jaccard >= 0.3  # four fifths of its pages are unchanged
    assert "year" in pair.relation.reason and "edition" in pair.relation.reason


def test_a_worn_scan_without_front_matter_matches_by_text_and_adopts_the_citation(
    runs: dict[str, Path],
) -> None:
    bare = identify_run(runs["bare"]).identity
    assert bare.level == "title"
    assert bare.citation.startswith("Lunar Relay Station Design. [text key ")

    (pair,) = match_results([runs["bare"], runs["full"]])
    assert pair.relation.overlap.shared_tokens >= 2

    assert adopt_fields(runs["bare"], runs["full"]) == "same-text"
    adopted = identify_run(runs["bare"]).identity
    assert adopted.citation == CITATION
    assert adopted.aliases == [bare.citation]
    assert adopted.bibliographic.title is not None
    assert adopted.bibliographic.title.provenance == "adopted"
    assert adopted.text_key.tokens == bare.text_key.tokens  # the text key is still its own


def test_an_unrelated_result_cannot_adopt_fields(runs: dict[str, Path]) -> None:
    with pytest.raises(ValueError, match="refusing to adopt"):
        adopt_fields(runs["cyrillic"], runs["full"])


def test_an_identity_is_loaded_when_written_and_computed_when_missing(
    runs: dict[str, Path],
) -> None:
    identity_path(runs["han"]).unlink(missing_ok=True)
    loaded = load_identity(runs["han"])

    assert read_identity(runs["han"]) == loaded.record
    assert len(loaded.anchors) == loaded.record.text_key.anchors
