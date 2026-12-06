"""An agent handoff accounts for edits and can be verified before human review."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.recovery.evaluation.metrics.reference.transcription import digest_pages
from book_ocr.recovery.evaluation.pilot.agent.check import check_path, checks_digest
from book_ocr.recovery.evaluation.pilot.prepare import write_json
from book_ocr.recovery.evaluation.pilot.session import Review
from tests.recovery.evaluation.pilot.test_flow_reference import _check, _complete
from tests.recovery.evaluation.pilot.test_flow_reference import bundle as bundle
from tests.recovery.evaluation.pilot.test_flow_reference import pilot as pilot

EVIDENCE = {"x0": 40, "y0": 30, "x1": 860, "y1": 70}


def test_a_retired_item_needs_evidence_and_remains_visible(bundle: Path) -> None:
    review = Review(bundle)
    page = "p0001"
    original = review.predraft(page)
    retired, *items = original["items"]
    edited = {**original, "items": items}
    verdicts = _complete(edited)
    with pytest.raises(
        ValueError, match=f"edits need evidence-backed corrections: {retired['item_id']}:flow"
    ):
        review.record_check(_check(review, page, verdicts, items=items))

    removal = {
        "item_id": retired["item_id"],
        "field": "flow",
        "verdict": "corrected",
        "evidence": EVIDENCE,
    }
    review.record_check(_check(review, page, [*verdicts, removal], items=items))
    report = review.verify_agent_checks()
    assert page not in report.incomplete
    assert report.by_field["flow"]["corrected"] == 1
    assert report.by_field["text"]["corrected"] == 0
    assert review.worksheet(page)["agent"]["retired"] == [retired["item_id"]]


def test_only_unsure_formulas_can_have_unparseable_latex(bundle: Path) -> None:
    review = Review(bundle)
    page = "p0001"
    draft = review.predraft(page)
    formula = draft["items"][0]
    formula["kind"] = "formula"
    formula["blocks"][0].update(kind="formula", latex="x =")
    write_json(review.predraft_path(page), draft)
    manifest = review.manifest.model_dump(mode="json")
    manifest["predraft_sha256"] = digest_pages(review.predraft_path(page).parent)
    write_json(bundle / "review.json", manifest)
    review = Review(bundle)
    field = {"item_id": formula["item_id"], "field": "latex"}
    with pytest.raises(ValueError, match="checked LaTeX does not parse"):
        review.record_check(_check(review, page, [{**field, "verdict": "confirmed"}], **draft))
    unsure = {**field, "verdict": "unsure", "reason": "faint exponent"}
    review.record_check(_check(review, page, [unsure], items=draft["items"]))
    assert review.verify_agent_checks().by_field["latex"]["unsure"] == 1


def test_changed_values_and_flow_need_correction_evidence(bundle: Path) -> None:
    review = Review(bundle)
    page = "p0001"
    draft = review.predraft(page)
    verdicts = _complete(draft)
    with pytest.raises(ValueError, match="page:printed_page"):
        review.record_check(_check(review, page, verdicts, printed_page="7"))
    draft["items"][0]["blocks"][0]["text"] = "Wrong but parses"
    with pytest.raises(ValueError, match="i0001:text"):
        review.record_check(_check(review, page, verdicts, items=draft["items"]))
    reordered = list(reversed(review.predraft(page)["items"]))
    with pytest.raises(ValueError, match="reordered items need evidence-backed flow corrections"):
        review.record_check(_check(review, page, verdicts, items=reordered))


def test_correction_evidence_requires_finite_coordinates(bundle: Path) -> None:
    review = Review(bundle)
    verdict = {
        "item_id": None,
        "field": "printed_page",
        "verdict": "corrected",
        "evidence": {**EVIDENCE, "x1": float("nan")},
    }
    with pytest.raises(ValueError, match="evidence lies outside the scan"):
        review.record_check(_check(review, "p0001", [verdict], printed_page="7"))


def test_report_checks_the_scan_frame_even_with_a_matching_digest(bundle: Path) -> None:
    review = Review(bundle)
    page = "p0001"
    draft = review.predraft(page)
    draft["height"] += 1
    write_json(review.predraft_path(page), draft)
    manifest = review.manifest.model_dump(mode="json")
    manifest["predraft_sha256"] = digest_pages(review.predraft_path(page).parent)
    write_json(bundle / "review.json", manifest)
    with pytest.raises(ValueError, match="pre-draft dimensions differ from the scan"):
        Review(bundle).verify_agent_checks()


def test_report_refuses_incomplete_and_counts_only_latest_checks(
    bundle: Path, pilot: dict[str, Path]
) -> None:
    review = Review(bundle)
    runner = CliRunner()
    args = ["pilot-review", "verify-agent-checks", str(bundle), "--pilot", str(pilot["pilot"])]
    incomplete = runner.invoke(book_app, args)
    assert incomplete.exit_code == 2
    progress = runner.invoke(book_app, [*args, "--allow-incomplete"])
    assert progress.exit_code == 0, progress.output
    report = json.loads(progress.stdout)
    assert report["complete_pages"] == 0
    assert report["by_field"]["printed_page"]["unchecked"] == 3
    review.record_check(_check(review, "p0001", []))
    for page in review.pages:
        review.record_check(_check(review, page, _complete(review.predraft(page))))
    complete = runner.invoke(book_app, args)
    assert complete.exit_code == 0, complete.output
    report = json.loads(complete.stdout)
    assert (report["complete_pages"], report["revisions"], report["incomplete"]) == (3, 4, {})
    assert report["agent_check_sha256"] == checks_digest(bundle)
    assert report["by_field"]["printed_page"]["confirmed"] == 3
    assert report["by_page_class"]["multi_column"]["printed_page"]["confirmed"] == 3


@pytest.mark.parametrize("artifact", ["scan", "predraft", "old check"])
def test_report_validates_saved_evidence(bundle: Path, artifact: str) -> None:
    review = Review(bundle)
    page = "p0001"
    review.record_check(_check(review, page, []))
    review.record_check(_check(review, page, _complete(review.predraft(page))))
    if artifact == "old check":
        path = check_path(bundle, page, 1)
        record = json.loads(path.read_bytes())
        record["predraft_sha256"] = "0" * 64
        path.write_text(json.dumps(record), encoding="ascii")
        message = "names another pre-draft"
    else:
        path = review.scan(page) if artifact == "scan" else review.predraft_path(page)
        path.write_bytes(path.read_bytes() + b"\n")
        message = "checksum changed"
    with pytest.raises(ValueError, match=message):
        review.verify_agent_checks()
