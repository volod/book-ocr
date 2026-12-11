"""The assisted identification commands: identify --assist and --proposal, and scan-identify."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.recovery.identity.assist.candidates import candidate_set
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.testing.identity_book import latin_book, layout, recover_book

RUNNER = CliRunner()
BOOK = latin_book()
KEEP_ALL = "\n".join(["none", "ada", *["keep"] * 7]) + "\n"


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return recover_book(tmp_path_factory.mktemp("cli-assist"), "full", {1: BOOK}, 1, layout(BOOK))


def _proposal(path: Path, digest: str) -> Path:
    payload = {
        "schema_id": "book-ocr.identity-proposal",
        "schema_version": "1.0.0",
        "kind": "book-ocr-identity-proposal",
        "reviewer": "planted-agent 1",
        "candidate_digest": digest,
        "subtitle": {"value": "A Field Guide", "pdf_page": 1, "quote": "A Field Guide"},
        "year": {"value": "2019", "pdf_page": 20, "quote": ""},
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_assist_writes_the_prompt_and_says_how_to_fold_the_answer_in(run: Path) -> None:
    done = RUNNER.invoke(book_app, ["identify", str(run), "--assist"])

    assert done.exit_code == 0, done.output
    assert "identity/prompt.md" in done.output and "--proposal" in done.output
    assert (run / "identity" / "prompt.md").is_file()


def test_a_proposal_is_folded_in_and_a_stale_one_is_refused(run: Path, tmp_path: Path) -> None:
    stale = RUNNER.invoke(
        book_app,
        ["identify", str(run), "--proposal", str(_proposal(tmp_path / "a.json", "0" * 64))],
    )
    assert stale.exit_code == 2 and "another candidate set" in stale.output

    current = _proposal(tmp_path / "b.json", candidate_set(run, load_book(run)).digest)
    done = RUNNER.invoke(book_app, ["identify", str(run), "--proposal", str(current)])

    assert done.exit_code == 0, done.output
    assert "proposal subtitle: 'A Field Guide' on PDF 1 (agrees with the record)" in done.output
    assert "proposal year: '2019' on PDF 20 (refused: PDF page 20 is not one" in done.output
    assert (run / "identity" / "agent-proposal.json").is_file()


def test_scan_identify_walks_every_field_and_prints_the_citation(run: Path) -> None:
    (run / "identity" / "agent-proposal.json").unlink(missing_ok=True)
    done = RUNNER.invoke(book_app, ["scan-identify", str(run)], input=KEEP_ALL)

    assert done.exit_code == 0, done.output
    for name in ("title", "subtitle", "creators", "edition", "year", "publisher", "isbn"):
        assert f"Decide {name}" in done.output
    assert "No field changed; nothing recorded." in done.output
    assert "citation: Example, A., & Sample, B. (Eds.). (2019)." in done.output


def test_scan_identify_waiting_for_a_second_opinion_exits_one(run: Path) -> None:
    done = RUNNER.invoke(book_app, ["scan-identify", str(run)], input="claude\nn\n")

    assert done.exit_code == 1, done.output
    assert "no decision recorded" in done.output
