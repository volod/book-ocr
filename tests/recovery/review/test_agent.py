"""Agent imports are bound to a page and preserve existing decisions."""

import pytest

from book_ocr.contracts.resolve import CorrectionEdit, ReviewerDecisions
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.resolve.anchor import block_anchor
from book_ocr.recovery.resolve.io import decisions_path, write_decisions
from book_ocr.recovery.review.agent import import_agent_edits, require_applied
from book_ocr.testing.review_run import body, ledger_bytes, read_page_ledger, reresolve, write_run


def test_import_is_idempotent_atomic_and_applied_on_resume(tmp_path):
    run = write_run(tmp_path, body("One digit 8"))
    before = ledger_bytes(run)
    block = read_page_ledger(run).blocks[0]
    edit = CorrectionEdit(
        edit_id="agent:a",
        page_id="p0001",
        block_id=block.block_id,
        anchor=block_anchor(block),
        author="reviewer",
        start=10,
        end=11,
        raw_text="8",
        replacement="9",
        source=f"agent:{read_config(run).source.sha256}:test",
        evidence="scan shows 9",
    )
    path = tmp_path / "proposal.json"

    def propose(*edits):
        write_decisions(
            path,
            ReviewerDecisions(
                schema_id="book-ocr.reviewer-decisions",
                schema_version="1.0.0",
                kind="book-ocr-reviewer-decisions",
                edits=list(edits),
            ),
        )
        return import_agent_edits(run, path)

    for change in (
        {"anchor": "0" * 64},
        {"source": "other"},
        {"raw_text": "0"},
        {"page_id": "../bad"},
        {"edit_id": "agent:b"},
    ):
        with pytest.raises(ValueError):
            propose(edit, edit.model_copy(update=change))
        assert not decisions_path(run).exists()
    assert propose(edit) == 1
    assert propose(edit) == 0
    with pytest.raises(ValueError, match="not applied"):
        require_applied(run)
    assert reresolve(run).blocks[0].text == "One digit 9"
    require_applied(run)
    with pytest.raises(ValueError, match="conflicting"):
        propose(edit.model_copy(update={"replacement": "3"}))
    assert ledger_bytes(run) == before
