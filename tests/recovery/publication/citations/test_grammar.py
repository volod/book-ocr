"""A custom grammar stays portable and refuses malformed operator input."""

from pathlib import Path

import pytest

from book_ocr.recovery.publication.citations.grammar import load_grammar, parse_grammar

_REQUIRED = "page: {cues: [page]}\nindex: {titles: [Subject Index]}\n"


def test_custom_grammar_matches_technical_kinds_and_reference_cues(tmp_path: Path) -> None:
    path = tmp_path / "grammar.yaml"
    with pytest.raises(ValueError, match="not found"):
        load_grammar(path)
    path.write_text(
        "figure: {cues: [Plate, Plates], number: '[A-Z][0-9]+'}\n"
        "chapter: {cues: [Chapter], number: '[0-9]+', levels: [chapter]}\n" + _REQUIRED
    )
    grammar = load_grammar(path)
    figure, chapter = grammar.kinds
    assert grammar.name == path.name and grammar.index_titles == {"subject index"}
    assert figure.inventory and figure.phrase.search("See Plate A4.")
    assert not figure.phrase.search("See Plate A4-{{book-ocr-marker:unresolved:p1-b1:0-1}}")
    assert not chapter.inventory and chapter.levels == ("chapter",)
    assert chapter.number.fullmatch("3") and not chapter.phrase.search("Chapter 3.2.")
    assert grammar.page_phrase.search("see page iv")


@pytest.mark.parametrize(
    ("contents", "problem"),
    [
        ("[]", "must be a mapping"),
        ("1: foo", "keys must be strings"),
        ("other: {}\n" + _REQUIRED, "unknown reference grammar keys"),
        ("index: {}", "needs page cues"),
        ("page: {}", "needs index titles"),
        ("figure: {cues: []}\n" + _REQUIRED, "non-empty list"),
        ("figure: {cues: [42]}\n" + _REQUIRED, "non-empty strings"),
        ("figure: {cues: [Plate]}\n" + _REQUIRED, "number pattern is missing"),
        ("figure: {cues: [Plate], number: '['}\n" + _REQUIRED, "does not compile"),
        (
            "figure: {cues: [Plate], number: a, levels: [part]}\n" + _REQUIRED,
            "does not take levels",
        ),
    ],
)
def test_rejects_malformed_grammar(contents, problem) -> None:
    with pytest.raises(ValueError, match=problem):
        parse_grammar(contents, "fixture")
