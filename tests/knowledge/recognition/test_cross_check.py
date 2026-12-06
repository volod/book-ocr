"""Planted cross-check errors, opt-in, and advisory verdicts through the normal CLI."""

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.recognition_review import RecognitionReviewEntry
from book_ocr.contracts.review import ReviewQueue
from book_ocr.knowledge import align_taxonomy
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.config import RunRequest, load_request_file
from book_ocr.recovery.pipeline.runner import resume_run, start_run
from book_ocr.recovery.resolve.constants import OVERLAY_FILENAME, RESOLVED_FILENAME
from book_ocr.recovery.resolve.io import decisions_path
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.freshness import StaleQueue
from book_ocr.recovery.review.io import queue_path, read_queue
from book_ocr.recovery.review.worksheet.server import QueueHandler
from book_ocr.recovery.review.worksheet.session import QueueWorksheet
from book_ocr.testing import ontology_pages as plant
from book_ocr.testing.taxonomy_scheme import manifest
from tests.helpers.worksheet_http import worksheet_request

_GOLD = {
    ("mapping-gap", "99", "attitude sensor", None),
    ("index-term-absent", "1", "attitude sensor", 1),
    ("near-miss", "att1tude sensor", "attitude sensor", None),
    ("near-miss", "Orbits and Sysyems", "Orbits and Systems", None),
    ("acronym-expansion", "DPI: Detector Phase Integrator", "DPI: Detector Pulse Integrator", None),
    ("symbol-unit", "q: kg", "q: Pa", None),
}


@pytest.fixture
def cross_check_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    layout = plant.layout()
    page = list(layout[1])
    page[7] = (*page[7][:-1], "A sun sensor is a type of att1tude sensor.")
    page[10] = (*page[10][:-1], "Where $q$ is the dynamic pressure, nominally 12 kg.")
    page[12] = (*page[12][:-1], "Detector Phase Integrator (DPI) and Optical sens0r.")
    page[16] = (
        *page[16][:-1],
        "Orbits and Sysyems. The same chapter discusses orbits and systems.",
    )
    layout[1] = tuple(page)
    index = list(layout[4])
    index[1] = (*index[1][:-1], "attitude sensor, 1, 99\n" + plant.INDEX)
    layout[4] = tuple(index)
    monkeypatch.setattr(plant, "layout", lambda: layout)
    run = plant.ontology_run(_scan(tmp_path), tmp_path / "runs")
    build_structure(run)
    return run


def test_cli_raises_planted_flags_and_advisory_reviews(
    cross_check_run: Path, tmp_path: Path
) -> None:
    run = cross_check_run
    before = _recognition_bytes(run)
    args = ["review-queue", "build", str(run)]
    assert CliRunner().invoke(book_app, args).exit_code == 0
    assert not read_queue(queue_path(run)).recognition
    result = CliRunner().invoke(book_app, [*args, "--cross-check"])
    assert result.exit_code == 0, result.output
    queue = read_queue(queue_path(run))
    assert queue.recognition_cross_check
    near = _check_gold(run, queue)

    spot = [row for row in queue.recognition if row.reason == "index-term-absent"][:1]
    sample = tmp_path / "sample"
    sample.write_text("\n".join(row.entry_id for row in (near, *spot)), encoding="ascii")
    worksheet = QueueWorksheet(run, sample, recognition_only=True)
    opened = CliRunner().invoke(book_app, ["review-queue", "open", str(run), "--help"])
    assert opened.exit_code == 0 and "--recognition" in opened.output
    _review(worksheet, "confirm-flag")
    _review(worksheet, "reject-flag")
    assert worksheet.state()["pending"] == 0

    report = (run / "metadata" / "processing_report.md").read_text(encoding="ascii")
    assert f"{len(queue.recognition)} raised, 1 confirmed, 1 rejected" in report
    expected = queue_path(run).read_bytes()
    resume_run(run, registry=plant.ontology_registry())
    assert CliRunner().invoke(book_app, args).exit_code == 0
    assert queue_path(run).read_bytes() == expected
    assert _recognition_bytes(run) == before
    assert not decisions_path(run).exists()
    assert CliRunner().invoke(book_app, [*args, "--no-cross-check"]).exit_code == 0
    assert not read_queue(queue_path(run)).recognition_cross_check
    with pytest.raises(StaleQueue):
        worksheet.state()
    assert CliRunner().invoke(book_app, [*args, "--cross-check"]).exit_code == 0
    assert queue_path(run).read_bytes() == expected


def _check_gold(run: Path, queue: ReviewQueue) -> RecognitionReviewEntry:
    signatures = {
        (row.reason, row.observed, row.expected, row.target_page) for row in queue.recognition
    }
    assert signatures >= _GOLD
    near = next(row for row in queue.recognition if row.observed == "att1tude sensor")
    assert {row.pdf_page for row in near.evidence} == {1, 4}
    assert all(row.crop and (run / row.crop).is_file() for row in queue.recognition)

    return near


def _review(worksheet: QueueWorksheet, action: str) -> None:
    state = worksheet.state()
    entry: Any = state["entry"]
    page_url = entry.get("target_url", entry["page_url"] + "?evidence=1")
    media = {"worksheet": worksheet}
    assert worksheet_request(QueueHandler, media, "GET", entry["crop_url"])[2].startswith(
        b"\x89PNG"
    )
    assert worksheet_request(QueueHandler, media, "GET", page_url)[2].startswith(b"%PDF")
    body = {"entry_id": entry["entry_id"], "revision": state["revision"]}
    reply = worksheet_request(
        QueueHandler, media, "POST", "/api/decision", {**body, "action": "accept-raw"}
    )
    assert reply[0] == 400
    reply = worksheet_request(
        QueueHandler, media, "POST", "/api/decision", {**body, "action": action}
    )
    assert reply[0] == 200, reply[2]


def test_accepted_reference_label_adds_expected_reading(
    cross_check_run: Path, tmp_path: Path
) -> None:
    scheme = tmp_path / "terms.csv"
    scheme.write_text(
        "id,pref_label,alt_labels,broader\nattitude,Optical sensor,Attitude sensor,\n",
        encoding="ascii",
    )
    align_taxonomy(cross_check_run, [manifest(scheme, "terms")])
    before, _ = build_review_queue(cross_check_run, cross_check=True)
    assert not any(row.expected == "Optical sensor" for row in before.recognition)
    worksheet = QueueWorksheet(cross_check_run, taxonomy_only=True)
    state = worksheet.state()
    entry: Any = state["entry"]
    reply = worksheet_request(
        QueueHandler,
        {"worksheet": worksheet},
        "POST",
        "/api/decision",
        {"entry_id": entry["entry_id"], "revision": state["revision"], "action": "accept-mapping"},
    )
    assert reply[0] == 200 and json.loads(reply[2])["rebuild_required"]
    with pytest.raises(StaleQueue):
        worksheet.state()
    after, _ = build_review_queue(cross_check_run)
    near = next(row for row in after.recognition if row.expected == "Optical sensor")
    assert near.observed == "Optical sens0r"
    assert near.confusion == "0/O"
    assert near.mapping_id == entry["entry_id"]


def test_profile_default_and_missing_structure(tmp_path: Path) -> None:
    profile = tmp_path / "profile.yaml"
    profile.write_text("recognition_cross_check: true\n", encoding="ascii")
    pdf = _scan(tmp_path)
    request = RunRequest(source=pdf, stages=plant.ontology_stages(), **load_request_file(profile))
    run = start_run(request, tmp_path / "runs", plant.ontology_registry()).run_dir
    with pytest.raises(ValueError, match="run book-ocr structure"):
        build_review_queue(run)
    assert not queue_path(run).exists()
    build_structure(run)
    queue, _ = build_review_queue(run)
    assert queue.recognition_cross_check


def _scan(root: Path) -> Path:
    library = root / "library"
    library.mkdir()
    return plant.ontology_pdf(library / "plant.pdf")


def _recognition_bytes(run: Path) -> dict[Path, bytes]:
    return {
        path: path.read_bytes()
        for name in ("blocks.json", OVERLAY_FILENAME, RESOLVED_FILENAME)
        for path in (run / "pages").glob(f"*/{name}")
    }
