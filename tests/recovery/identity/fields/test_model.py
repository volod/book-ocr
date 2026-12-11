"""A local model fills a field the rules missed, only with a value its cited page shows."""

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from book_ocr.recovery.identity.fields.read import FieldOptions
from book_ocr.recovery.identity.identify import IdentifyOptions, identify_run
from book_ocr.testing.identity_book import latin_book, layout, recover_book

# The year is printed, but not after a copyright mark, and the name is printed in lower case, so
# the rules leave both out.
BOOK = latin_book(
    creators=("ada example",),
    editors_label="",
    year="",
    publisher="Orbit House Press of the Lunar Relay Society",
    edition="Second edition, published in 2019",
    record="",
)
REPLY = {
    "year": {"value": "2019", "page": 2},
    "publisher": {"value": "Selene Books Ltd", "page": 1},
    "creators": [
        {"name": "Ada Example", "role": "author", "page": 1},
        {"name": "Zed Nobody", "role": "editor", "page": 1},
        "not an object",
    ],
}


class PlantedModel:
    """Answers every prompt with a fixed reply, and counts the calls."""

    def __init__(self, reply: Mapping[str, object], digest: str = "planted-1") -> None:
        self.reply = json.dumps(reply)
        self.version = digest
        self.calls = 0

    def digest(self) -> str:
        return self.version

    def answer(self, prompt: str) -> str:
        self.calls += 1
        assert "Lunar Relay Station Design" in prompt
        return self.reply


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return recover_book(tmp_path_factory.mktemp("model"), "model", {1: BOOK}, 1, layout(BOOK))


def _options(model: PlantedModel) -> IdentifyOptions:
    return IdentifyOptions(fields=FieldOptions(model=model))


def test_without_a_model_the_year_and_creator_are_missing(run: Path) -> None:
    identity = identify_run(run).identity

    assert identity.bibliographic.year is None and identity.bibliographic.creators == []
    assert identity.citation.startswith("Lunar Relay Station Design: A Field Guide (2nd ed.).")


def test_the_model_fills_the_year_and_its_unshown_value_is_refused(run: Path) -> None:
    model = PlantedModel(REPLY)
    identity = identify_run(run, _options(model)).identity

    year = identity.bibliographic.year
    assert year is not None and (year.normalized, year.provenance) == ("2019", "local-model")
    assert year.evidence[0].pdf_page == 2
    (creator,) = identity.bibliographic.creators
    assert (creator.family, creator.provenance) == ("Example", "local-model")
    assert identity.citation.startswith("Example, A. (2019). Lunar Relay Station Design")
    publisher = identity.bibliographic.publisher
    assert publisher is not None and publisher.provenance == "rule"
    refused = {r.field: r for r in identity.rejected}
    assert refused["publisher"].value == "Selene Books Ltd"
    assert refused["creators"].value == "Zed Nobody"
    assert "cited page does not show it" in refused["publisher"].reason
    assert "model_cache_key" in identity.inputs


def test_the_answer_is_cached_by_model_digest_and_prompt(run: Path) -> None:
    first = PlantedModel(REPLY)
    identify_run(run, _options(first))
    again = PlantedModel({}, digest=first.version)
    identity = identify_run(run, _options(again)).identity
    other = PlantedModel({}, digest="planted-2")
    changed = identify_run(run, _options(other)).identity

    assert again.calls == 0 and identity.bibliographic.year is not None
    assert other.calls == 1 and changed.bibliographic.year is None
