"""The assisted prompt, the candidate digest, and folding an agent's proposal in."""

from pathlib import Path

import pytest

from book_ocr.recovery.identity.assist.candidates import candidate_set, pages_dir
from book_ocr.recovery.identity.assist.fold import fold_proposal, prepare_assist
from book_ocr.recovery.identity.assist.judge import judge, proposal_path
from book_ocr.recovery.identity.fields.declared import (
    clear,
    declared_path,
    no_declarations,
    read_declarations,
    write_declarations,
)
from book_ocr.recovery.identity.identify import identify_run
from book_ocr.recovery.publication.vault.load import load_book
from tests.recovery.identity.assist.helpers import (
    BODY_PAGE,
    COPYRIGHT_PAGE,
    authors,
    build_gapped,
    copy_run,
    proposal,
    value,
    write_proposal,
)

GAPPED_CITATION = (
    "Lunar Relay Station Design (2nd ed.). (2019). Orbit House Press. ISBN 9781234567897."
)
WITH_AUTHORS = (
    "Example, A., & Sample, B. (2019). Lunar Relay Station Design (2nd ed.). "
    "Orbit House Press. ISBN 9781234567897."
)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_gapped(tmp_path_factory.mktemp("assist"))


@pytest.fixture
def run(built: Path, tmp_path: Path) -> Path:
    return copy_run(built, tmp_path)


def digest(run: Path) -> str:
    return candidate_set(run, load_book(run)).digest


def test_assist_writes_the_prompt_and_every_candidate_page(run: Path) -> None:
    identity = identify_run(run).identity
    assert identity.citation == GAPPED_CITATION
    prompt = prepare_assist(run, identity)

    found = candidate_set(run, load_book(run))
    assert sorted(found.numbers()) == [1, 2, 3, 30, 31, 32, 33]  # front matter and back
    text = prompt.read_text(encoding="utf-8")
    assert found.digest in text and str(proposal_path(run)) in text
    assert "| creators | - | - | - |" in text  # what the rules could not read
    for page in found.pages:
        assert page.image is not None and page.image.is_file()
        assert f"`{page.image}`" in text and page.text_file.is_file()
    assert sorted(p.name for p in pages_dir(run).iterdir())[:2] == ["p0001.png", "p0001.txt"]
    prepare_assist(run, identity)
    assert candidate_set(run, load_book(run)).digest == found.digest  # repeats


def test_a_proposal_for_another_candidate_set_is_refused_whole(run: Path) -> None:
    stale = write_proposal(run, proposal("0" * 64, creators=authors()))

    with pytest.raises(ValueError, match="another candidate set"):
        fold_proposal(run, stale)
    assert not declared_path(run).exists()


def test_text_confirmed_values_enter_as_agent_and_image_values_wait(run: Path) -> None:
    answer = proposal(
        digest(run),
        creators=authors(),
        subtitle=value("A Field Guide", 1, "A Field Guide"),  # on the image, not in the text
        isbn=value("978-1-23456-780-7", COPYRIGHT_PAGE),  # a misread digit
        year=value("2019", BODY_PAGE),  # not a candidate page
        title=value("Lunar Relay Station Design", 1),  # the rules read it too
    )
    path = write_proposal(run, answer)

    folded = fold_proposal(run, path)

    assert folded.entered == ["creators"]
    by_field = {item.field: item.read_from for item in folded.judged}
    assert by_field == {
        "title": "text",
        "subtitle": "image",
        "creators": "text",
        "year": "refused",
        "isbn": "refused",
    }
    identity = folded.identity
    assert identity.citation == WITH_AUTHORS
    assert identity.aliases == [GAPPED_CITATION]
    assert {c.provenance for c in identity.bibliographic.creators} == {"agent"}
    assert identity.bibliographic.creators[0].evidence[0].pdf_page == COPYRIGHT_PAGE
    assert identity.bibliographic.subtitle is None
    reasons = {r.field: r.reason for r in identity.rejected}
    assert "enters when the operator accepts it" in reasons["subtitle"]
    assert "checksum fails" in reasons["isbn"]
    assert "not one of the candidate pages" in reasons["year"]
    assert "title" not in reasons and "creators" not in reasons
    assert identity.inputs["proposal_sha256"]
    declared = read_declarations(run)
    assert declared is not None and declared.subtitle is None
    assert identify_run(run).changed is False  # the record repeats


def test_an_isbn_in_its_thirteen_digit_form_is_confirmed_by_the_hyphenated_print(
    run: Path,
) -> None:
    answer = proposal(digest(run), isbn=value("9781234567897", COPYRIGHT_PAGE))
    (judged,) = judge(answer, candidate_set(run, load_book(run)))

    assert (judged.read_from, judged.normalized()) == ("text", "9781234567897")


def test_a_field_the_operator_cleared_is_not_refilled_by_the_agent(run: Path) -> None:
    write_declarations(run, clear(no_declarations(), "creators"))
    path = write_proposal(run, proposal(digest(run), creators=authors()))

    folded = fold_proposal(run, path)

    assert folded.entered == []
    assert folded.identity.bibliographic.creators == []
