"""Score saved local PDF readings after verifying the accepted pilot reference."""

import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from statistics import mean
from typing import Any

from book_ocr.contracts.classes import PilotSelection
from book_ocr.contracts.pilot_review import PilotReferenceAcceptance
from book_ocr.recovery.evaluation.compare.selection.bootstrap import (
    interval_status,
    page_bootstrap_interval,
)
from book_ocr.recovery.evaluation.metrics.constants import LANE_EXISTING, REFERENCE_PAGES_DIRNAME
from book_ocr.recovery.evaluation.metrics.reference.transcription import (
    RefPage,
    load_reference,
    require_formulas,
    verify_reference_digest,
)
from book_ocr.recovery.evaluation.metrics.report import LaneScore, ScoreReport
from book_ocr.recovery.evaluation.metrics.resolved import load_resolved
from book_ocr.recovery.evaluation.metrics.score import score_submissions
from book_ocr.recovery.evaluation.metrics.submission import PageSubmission, load_citations
from book_ocr.recovery.evaluation.survey.pdf_eval.readings import baseline_text, blocks_of
from book_ocr.recovery.evaluation.survey.pdf_eval.run import LANES, REPORT, raw_page
from book_ocr.recovery.pipeline.source import sha256_file

_METRICS = {
    "character_error_rate": -1,
    "word_error_rate": -1,
    "reading_order_agreement": 1,
    "formula_fidelity": 1,
    "table_similarity": 1,
    "figure_overlap": 1,
    "caption_association": 1,
    "printed_page_accuracy": 1,
}
_CONTROL_LANES = {"baseline", "standalone"}


def _check_pages(reference: Sequence[RefPage], pages: list[dict[str, Any]]) -> None:
    expected = {
        (item["pdf_page"], item["width"], item["height"], item["page_class"]) for item in pages
    }
    actual = {(p.pdf_page, p.width, p.height, p.page_class) for p in reference}
    if len(expected) != len(pages) or actual != expected:
        raise ValueError(
            "reference pages, native pixel frames, or page classes differ from the pilot"
        )


def _check_accepts(
    directory: Path, reference: Path, acceptance: Path, pages: list[dict[str, Any]]
) -> None:
    record = PilotReferenceAcceptance.model_validate_json(acceptance.read_bytes())
    if record.pilot_sha256 != sha256_file(directory / "pilot-selection.json"):
        raise ValueError("acceptance was issued for a different frozen pilot")
    accepted = {row.pdf_page: row.page_sha256 for row in record.pages}
    expected = {
        page["pdf_page"]: sha256_file(reference / REFERENCE_PAGES_DIRNAME / f"{page['id']}.json")
        for page in pages
    }
    if accepted != expected:
        raise ValueError("acceptances must cover the exact reference file for every pilot page")


def _baseline(directory: Path, lane: dict[str, Any]) -> list[PageSubmission]:
    sidecar = directory / "baseline.citations.json"
    if not sidecar.is_file():
        return []
    successful = {page["pdf_page"] for page in lane["pages"] if page["status"] == "success"}
    return [
        item
        for item in load_citations(sidecar)
        if item.pdf_page in successful and any(baseline_text(block.text) for block in item.blocks)
    ]


def _structured(directory: Path, name: str, lane: dict[str, Any]) -> list[PageSubmission]:
    submissions = []
    for page in lane.get("pages", []):
        if page["status"] != "success":
            continue
        raw = raw_page(directory, page["id"])
        if raw["status"] != "success":
            raise ValueError(
                f"saved result for {name} on page {page['pdf_page']} is missing or failed"
            )
        blocks = blocks_of(raw, page["width"], page["height"])
        submissions.append(PageSubmission(name, page["pdf_page"], tuple(blocks), False))
    return submissions


def _submissions(directory: Path, lanes: dict[str, Any]) -> list[PageSubmission]:
    results = []
    for name in LANES.keys() & lanes.keys():
        lane = lanes[name]
        target = directory / name
        if name == "baseline":
            results.extend(_baseline(target, lane))
        elif name == "standalone":
            if relative := lane.get("run"):
                results.extend(
                    replace(page, lane="standalone") for page in load_resolved(target / relative)
                )
        else:
            results.extend(_structured(target, name, lane))
    return results


def _check_controls(
    main: Path,
    controls: Path,
    recorded: dict[str, Any],
    other: dict[str, Any],
) -> None:
    pilot_file = "pilot-selection.json"
    if sha256_file(controls / pilot_file) != sha256_file(main / pilot_file):
        raise ValueError("the control evaluation used a different frozen pilot")
    if other["source_sha256"] != recorded["source_sha256"]:
        raise ValueError("the control evaluation used a different source PDF")
    frame_keys = ("id", "pdf_page", "width", "height")
    main_frames = [tuple(page[key] for key in frame_keys) for page in recorded["pages"]]
    other_frames = [tuple(page[key] for key in frame_keys) for page in other["pages"]]
    if main_frames != other_frames:
        raise ValueError("the control evaluation has different pilot page frames")


def _paired_inputs(
    directory: Path, recorded: dict[str, Any], controls: Path | None
) -> list[PageSubmission]:
    lanes = recorded["lanes"]
    if controls is None:
        return _submissions(directory, lanes)
    other = json.loads((controls / REPORT).read_text(encoding="ascii"))
    _check_controls(directory, controls, recorded, other)
    new_controls = {name: lane for name, lane in other["lanes"].items() if name in _CONTROL_LANES}
    own = {name: lane for name, lane in lanes.items() if name not in new_controls}
    return _submissions(directory, own) + _submissions(controls, new_controls)


def _paired(baseline: LaneScore, candidate: LaneScore) -> dict[str, object]:
    indexed = {page.pdf_page: page for page in baseline.pages if page.submitted}
    grouped: dict[str, dict[str, list[float]]] = {
        page_class: {} for page_class in baseline.by_page_class
    }
    for page in candidate.pages:
        control = indexed.get(page.pdf_page)
        if control is None or not page.submitted:
            continue
        metrics = grouped[page.page_class]
        for name, direction in _METRICS.items():
            old, new = getattr(control, name).value, getattr(page, name).value
            if old is not None and new is not None:
                metrics.setdefault(name, []).append(direction * (new - old))
    return {page_class: _intervals(metrics) for page_class, metrics in grouped.items()}


def _intervals(metrics: dict[str, list[float]]) -> dict[str, object]:
    measured: dict[str, object] = {}
    for name, deltas in metrics.items():
        low, high = page_bootstrap_interval(deltas)
        measured[name] = {
            "paired_pages": len(deltas),
            "mean_gain": mean(deltas),
            "interval": [low, high],
            "direction": interval_status(low, high),
        }
    return measured


def score_pdf_evaluation(
    directory: Path,
    reference_dir: Path,
    acceptance: Path,
    controls: Path | None = None,
) -> tuple[ScoreReport, dict[str, object]]:
    """Return the quality report and paired per-class margins for comparable metrics."""
    recorded = json.loads((directory / REPORT).read_text(encoding="ascii"))
    verify_reference_digest(reference_dir, acceptance, recorded["source_sha256"])
    reference = load_reference(reference_dir)
    require_formulas(reference)
    pilot = PilotSelection.model_validate_json((directory / "pilot-selection.json").read_bytes())
    if pilot.source_sha256 != recorded["source_sha256"]:
        raise ValueError("the evaluation source differs from its frozen pilot")
    classes = {page.page_id: page.represents for page in pilot.pages}
    if classes.keys() != {page["id"] for page in recorded["pages"]}:
        raise ValueError("the evaluation pages differ from their frozen pilot")
    pages = [{**page, "page_class": classes[page["id"]]} for page in recorded["pages"]]
    _check_pages(reference, pages)
    _check_accepts(directory, reference_dir, acceptance, pages)
    submissions = _paired_inputs(directory, recorded, controls)
    if not submissions:
        raise ValueError("the PDF evaluation has no successful pilot readings")
    report = score_submissions(reference, submissions)
    baseline = next((lane for lane in report.lanes if lane.lane == LANE_EXISTING), None)
    paired: dict[str, object] = {
        lane.lane: _paired(baseline, lane)
        for lane in report.lanes
        if baseline is not None and lane is not baseline
    }
    return report, paired
