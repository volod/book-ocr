"""The identify and identify-match commands."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.testing.identity_book import latin_book, layout, recover_book

RUNNER = CliRunner()
BOOK = latin_book()
WORN = latin_book(misread=0.03)


@pytest.fixture(scope="module")
def results(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    root = tmp_path_factory.mktemp("cli-identity")
    books = {1: BOOK, 2: WORN}
    full = recover_book(root, "full", books, 1, layout(BOOK))
    bare = recover_book(root, "bare", books, 2, layout(WORN, front=False))
    # A quick-start work directory holds one run: the commands accept either.
    return full.parent.parent, bare


def test_identify_prints_the_citation_and_writes_the_record(results: tuple[Path, Path]) -> None:
    full, _ = results
    done = RUNNER.invoke(book_app, ["identify", str(full)])

    assert done.exit_code == 0, done.output
    assert "citation: Example, A., & Sample, B. (Eds.). (2019). Lunar Relay" in done.output
    assert "level isbn; vault folder lunar-relay-station-design-ed2-example-2019" in done.output
    assert "metadata/document_identity.json" in done.output


def test_identify_match_names_the_relation_and_adopt_shares_the_citation(
    results: tuple[Path, Path],
) -> None:
    full, bare = results
    matched = RUNNER.invoke(book_app, ["identify-match", str(bare), str(full)])
    assert matched.exit_code == 0, matched.output
    assert ": same-text (anchor Jaccard" in matched.output
    assert "of 6 text-key tokens shared" in matched.output

    adopted = RUNNER.invoke(book_app, ["identify", str(bare), "--adopt", str(full)])
    assert adopted.exit_code == 0, adopted.output
    assert "adopted the fields of" in adopted.output and "(same-text)" in adopted.output
    assert "citation: Example, A., & Sample, B. (Eds.). (2019)." in adopted.output


def test_a_missing_result_and_a_single_result_are_refused(
    results: tuple[Path, Path], tmp_path: Path
) -> None:
    missing = RUNNER.invoke(book_app, ["identify", str(tmp_path / "absent")])
    single = RUNNER.invoke(book_app, ["identify-match", str(results[0])])

    assert missing.exit_code == 2 and "[error]" in missing.output
    assert single.exit_code == 2 and "[error]" in single.output
