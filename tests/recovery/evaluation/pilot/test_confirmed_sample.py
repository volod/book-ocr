"""A seeded sample of the agent's confirmed fields, for an independent re-check of the reference."""

import json
from pathlib import Path

from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.recovery.evaluation.pilot.agent.confirmed_sample import confirmed_sample
from book_ocr.recovery.evaluation.pilot.session import Review
from tests.recovery.evaluation.pilot.test_flow_reference import _check, _complete
from tests.recovery.evaluation.pilot.test_flow_reference import bundle as bundle
from tests.recovery.evaluation.pilot.test_flow_reference import pilot as pilot


def _record_checks(review: Review) -> int:
    confirmed = 0
    for entry in review.manifest.pages:
        verdicts = _complete(review.predraft(entry.id))
        verdicts[0] = {**verdicts[0], "verdict": "unsure", "reason": "blurred"}
        review.record_check(_check(review, entry.id, verdicts))
        confirmed += len(verdicts) - 1
    return confirmed


def test_the_sample_draws_only_confirmed_fields_and_repeats_for_a_seed(bundle: Path) -> None:
    review = Review(bundle)
    confirmed = _record_checks(review)
    rows = confirmed_sample(review, 4, seed=7)
    assert len(rows) == 4 < confirmed
    assert rows == confirmed_sample(Review(bundle), 4, seed=7)
    assert rows != confirmed_sample(review, 4, seed=8) or confirmed <= 4
    assert all(row.field != "printed_page" or row.item_id is None for row in rows)
    unsure = {(entry.id, None) for entry in review.manifest.pages}
    drawn = {(row.page_id, row.item_id) for row in rows if row.field == "printed_page"}
    assert not drawn & unsure, "an unsure verdict is never drawn"
    every = confirmed_sample(review, confirmed + 10, seed=0)
    assert len(every) == confirmed
    text = [row for row in every if row.field == "text"]
    assert text and all(row.regions and isinstance(row.value, list) for row in text)


def test_the_command_prints_the_sample_as_json(bundle: Path) -> None:
    _record_checks(Review(bundle))
    result = CliRunner().invoke(
        book_app, ["pilot-review", "sample-confirmed", str(bundle), "--size", "3", "--seed", "1"]
    )
    assert result.exit_code == 0, result.output
    rows = json.loads(result.output)
    assert len(rows) == 3
    assert {"page_id", "pdf_page", "item_id", "field", "regions", "value"} <= set(rows[0])
