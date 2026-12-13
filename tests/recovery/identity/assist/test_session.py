"""The interactive identification session, answered by a script."""

import json
from pathlib import Path

import pytest

from book_ocr.contracts.resolve import CorrectionEdit, ReviewerDecisions
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.identity.assist.candidates import candidate_set
from book_ocr.recovery.identity.assist.fold import fold_proposal
from book_ocr.recovery.identity.assist.session import IdentifySessionOptions, run_identify_session
from book_ocr.recovery.identity.fields.declared import declared_path, read_declarations
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.ledger.io import read_ledger
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.resolve.anchor import block_anchor
from book_ocr.recovery.resolve.io import decisions_path, write_decisions
from book_ocr.testing.identity_book import identity_registry
from tests.recovery.identity.assist.helpers import (
    BOOKS,
    Script,
    authors,
    build_gapped,
    copy_run,
    proposal,
    value,
    write_proposal,
)

OPTIONS = IdentifySessionOptions(reviewer="tester")
KEEP_REST = [("Decide edition", "keep"), ("Decide year", "keep")]
SUBTITLE = "Lunar Relay Station Design: A Field Guide (2nd ed.)."


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_gapped(tmp_path_factory.mktemp("session"))


@pytest.fixture
def run(built: Path, tmp_path: Path) -> Path:
    return copy_run(built, tmp_path)


def with_proposal(run: Path) -> None:
    found = candidate_set(run, load_book(run))
    write_proposal(
        run,
        proposal(
            found.digest, creators=authors(), subtitle=value("A Field Guide", 1, "A Field Guide")
        ),
    )


def test_without_a_proposal_the_session_can_wait_for_a_second_opinion(run: Path) -> None:
    script = Script(
        ("Ask a second opinion", "claude"),
        ("Decide the fields now anyway?", "n"),
    )

    assert run_identify_session(run, script.ask, script.say, OPTIONS) is None
    assert script.done() and not declared_path(run).exists()
    assert any("Follow the instructions in" in line and "prompt.md" in line for line in script.said)


def test_an_image_value_enters_only_when_the_operator_accepts_it(run: Path) -> None:
    with_proposal(run)
    keep = Script(
        ("Your name", "ada"),
        ("Decide title", "keep"),
        ("Decide subtitle", "keep"),  # the agent read it from the image: not accepted
        ("Decide creators", "keep"),
        *KEEP_REST,
        ("Decide publisher", "keep"),
        ("Decide isbn", "keep"),
    )
    kept = run_identify_session(run, keep.ask, keep.say, OPTIONS)
    assert kept is not None and kept.bibliographic.subtitle is None
    assert keep.done() and "No field changed; nothing recorded." in keep.said

    accept = Script(
        ("Your name", "ada"),
        ("Decide title", "keep"),
        ("Decide subtitle", "accept"),
        ("Decide creators", "accept"),
        *KEEP_REST,
        ("Decide publisher", "keep"),
        ("Decide isbn", "keep"),
        ("Record these decisions?", "y"),
    )
    identity = run_identify_session(run, accept.ask, accept.say, OPTIONS)

    assert accept.done() and identity is not None
    subtitle = identity.bibliographic.subtitle
    assert subtitle is not None and subtitle.provenance == "agent-image"
    assert subtitle.evidence[0].pdf_page == 1 and subtitle.note.endswith("accepted by ada")
    assert identity.citation.startswith("Example, A., & Sample, B. (2019). " + SUBTITLE)
    assert not any(r.field in ("subtitle", "creators") for r in identity.rejected)


def test_an_operator_declaration_survives_a_review_decision_on_the_title_page(
    run: Path,
) -> None:
    with_proposal(run)
    script = Script(
        ("Your name", "ada"),
        ("Decide title", "keep"),
        ("Decide subtitle", "keep"),
        ("Decide creators", "accept"),
        *KEEP_REST,
        ("Decide publisher", "correct"),
        ("Value as printed", "Orbit House"),
        ("PDF page", ""),  # looked up elsewhere: no page
        ("A note", "the imprint's short name"),
        ("Decide isbn", "keep"),
        ("Record these decisions?", "y"),
    )
    declared = run_identify_session(run, script.ask, script.say, OPTIONS)
    assert declared is not None and script.done()
    publisher = declared.bibliographic.publisher
    assert publisher is not None and publisher.provenance == "operator"
    assert publisher.note == "declared by ada: the imprint's short name"
    old = candidate_set(run, load_book(run)).digest

    _review_title_page(run, "Orbit House Press", "Orbit Hous Press")
    out = run / "projection"
    project_corpus(run, out, "local-only")
    again = read_identity(run)

    assert again is not None and again.inputs != declared.inputs
    assert again.bibliographic.publisher == publisher
    assert again.citation == declared.citation
    (sidecar, *_) = sorted(out.glob("*.metadata.json"))
    assert json.loads(sidecar.read_bytes())["document_citation"] == declared.citation
    assert candidate_set(run, load_book(run)).digest != old
    with pytest.raises(ValueError, match="another candidate set"):
        fold_proposal(run, run / "identity" / "agent-proposal.json")
    assert read_declarations(run) is not None


def test_a_correction_is_asked_again_until_its_isbn_checksum_holds(run: Path) -> None:
    script = Script(
        ("Ask a second opinion", "none"),
        ("Your name", "ada"),
        ("Decide title", "keep"),
        ("Decide subtitle", "keep"),
        ("Decide creators", "correct"),
        ("Creators as printed", "Ada Example; Ben Sample"),
        ("Role", "editor"),
        ("PDF page", "99"),  # outside the scan
        ("PDF page", "1"),
        *KEEP_REST,
        ("Decide publisher", "keep"),
        ("Decide isbn", "correct"),
        ("Value as printed", "978-1-23456-780-7"),
        ("Value as printed", "978-0-306-40615-7"),
        ("PDF page", ""),
        ("A note", ""),
        ("Record these decisions?", "y"),
    )
    identity = run_identify_session(run, script.ask, script.say, OPTIONS)

    assert script.done() and identity is not None
    assert identity.bibliographic.primary_isbn == "9780306406157"
    assert [c.role for c in identity.bibliographic.creators] == ["editor", "editor"]
    assert identity.citation.startswith("Example, A., & Sample, B. (Eds.). (2019).")
    assert any("checksum fails" in line for line in script.said)


def _review_title_page(run: Path, before: str, after: str) -> None:
    """A reviewer edit on the title page's publisher line, then the run resumed."""
    ledger = read_ledger(run / "pages" / "p0001" / "blocks.json")
    block = next(b for b in ledger.blocks if b.readings[0].text == before)
    edit = CorrectionEdit(
        edit_id="rev-title",
        page_id="p0001",
        block_id=block.block_id,
        anchor=block_anchor(block),
        author="reviewer",
        start=0,
        end=len(before),
        raw_text=before,
        replacement=after,
        evidence="the reviewer read the crop",
        source="reviewer",
    )
    write_decisions(
        decisions_path(run),
        ReviewerDecisions(
            schema_id="book-ocr.reviewer-decisions",
            schema_version="1.0.0",
            kind="book-ocr-reviewer-decisions",
            edits=[edit],
        ),
    )
    resume_run(run, registry=identity_registry(BOOKS))
    build_structure(run)
