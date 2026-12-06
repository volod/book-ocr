"""The standalone worksheet uses the same review records and anchor checks as recovery."""

import json
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.recovery.ledger.assemble import assemble
from book_ocr.recovery.ledger.io import write_ledger
from book_ocr.recovery.pipeline.config import read_config, write_config
from book_ocr.recovery.pipeline.source import sha256_file
from book_ocr.recovery.resolve.io import decisions_path
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.decide import apply_review_decision
from book_ocr.recovery.review.freshness import StaleQueue
from book_ocr.recovery.review.io import queue_path, read_queue, write_queue
from book_ocr.recovery.review.worksheet import server
from book_ocr.recovery.review.worksheet.session import QueueWorksheet
from book_ocr.testing.review_run import HEIGHT, WIDTH, body, ledger_bytes, reresolve, write_run
from tests.helpers.worksheet_http import worksheet_request


@pytest.fixture
def run(tmp_path: Path) -> Path:
    run = write_run(
        tmp_path,
        body("Setting 5", confidence=0.5),
        body("Setting S", engine="b"),
        body("Weak later line", y0=100, y1=130, confidence=0.5),
        body("Weak last line", y0=160, y1=190, confidence=0.5),
    )
    source = run / "source" / "book.pdf"
    source.parent.mkdir()
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 70), "Synthetic page")
        pdf.save(source)
    config = read_config(run)
    record = config.source.model_copy(
        update={"sha256": sha256_file(source), "size_bytes": source.stat().st_size}
    )
    write_config(run, config.model_copy(update={"source": record}))
    build_review_queue(run)
    return run


def _http(
    worksheet: QueueWorksheet, method: str, path: str, body: object = None, **headers: str
) -> tuple[int, bytes, bytes]:
    return worksheet_request(
        server.QueueHandler, {"worksheet": worksheet}, method, path, body, **headers
    )


def _get(worksheet: QueueWorksheet) -> dict[str, Any]:
    code, _, raw = _http(worksheet, "GET", "/api/queue")
    assert code == 200
    return json.loads(raw)


def _decision(state: dict[str, Any], action: str, text: str = "") -> dict[str, str]:
    return {
        "entry_id": state["entry"]["entry_id"],
        "revision": state["revision"],
        "action": action,
        "text": text,
    }


@pytest.mark.parametrize(
    "action", ["accept-raw", "accept-candidate", "enter-text", "mark-illegible"]
)
def test_http_decision_matches_writer_and_resumes(run: Path, tmp_path: Path, action: str) -> None:
    other = tmp_path / "direct" / "review" / "queue.json"
    other.parent.mkdir(parents=True)
    other.write_bytes(queue_path(run).read_bytes())
    unchanged = ledger_bytes(run)
    worksheet = QueueWorksheet(run)
    initial = _get(worksheet)
    assert initial["position"] == 0 and initial["pending"] == 3
    request = _decision(initial, action, "9:14" if action == "enter-text" else "")
    code, _, result = _http(worksheet, "POST", "/api/decision", request)
    assert code == 200, result
    assert json.loads(result)["position"] == 1
    direct = "enter-text:9:14" if action == "enter-text" else action
    apply_review_decision(other, 0, direct)
    assert queue_path(run).read_bytes() == other.read_bytes()
    assert decisions_path(run).read_bytes() == other.with_name("decisions.json").read_bytes()
    assert ledger_bytes(run) == unchanged
    assert _get(QueueWorksheet(run))["position"] == 1
    assert _http(worksheet, "POST", "/api/decision", request)[0] == 409


def test_http_shows_crop_and_verified_pdf_page(run: Path) -> None:
    worksheet = QueueWorksheet(run)
    entry = _get(worksheet)["entry"]
    assert entry["pdf_page"] == 1
    assert entry["raw_text"] == "5" and entry["candidate"] == "S"
    for url, media in (
        ("/", b"text/html"),
        ("/worksheet.css", b"text/css"),
        ("/worksheet.js", b"text/javascript"),
        (entry["crop_url"], b"image/png"),
    ):
        code, headers, body = _http(worksheet, "GET", url)
        assert code == 200 and media in headers and body
        assert b"Cache-Control: no-store" in headers
    code, headers, body = _http(worksheet, "GET", entry["page_url"])
    assert code == 200 and b"application/pdf" in headers
    with pymupdf.open(stream=body) as pdf:
        assert pdf.page_count == 1 and pdf[0].get_text().strip() == "Synthetic page"


def test_sample_limits_reads_and_decisions_and_resumes_in_order(run: Path, tmp_path: Path) -> None:
    queue = read_queue(queue_path(run))
    first, second, third = queue.entries
    sample = tmp_path / "sample.txt"
    sample.write_text(f"{third.entry_id}\n{second.entry_id}\n", encoding="ascii")
    worksheet = QueueWorksheet(run, sample)
    initial = _get(worksheet)
    assert initial["total"] == 2 and initial["entry"]["entry_id"] == second.entry_id
    assert _http(worksheet, "GET", "/api/queue?position=2")[0] == 404
    assert _http(worksheet, "GET", "/page/2.pdf")[0] == 404
    outside = {**_decision(initial, "accept-raw"), "entry_id": first.entry_id}
    assert _http(worksheet, "POST", "/api/decision", outside)[0] == 404
    assert _http(worksheet, "POST", "/api/decision", _decision(initial, "accept-raw"))[0] == 200
    assert _get(QueueWorksheet(run, sample))["entry"]["entry_id"] == third.entry_id
    assert [entry.verdict for entry in read_queue(queue_path(run)).entries] == [
        "",
        "accept-raw",
        "",
    ]
    assert _get(QueueWorksheet(run))["entry"]["entry_id"] == first.entry_id
    sample.write_text("unknown-entry\n", encoding="ascii")
    with pytest.raises(ValueError, match="absent from the queue"):
        QueueWorksheet(run, sample)


def test_stale_queue_refused_before_and_after_open(run: Path) -> None:
    worksheet = QueueWorksheet(run)
    initial = _get(worksheet)
    saved = queue_path(run).read_bytes()
    new_ledger = assemble("p0001", 1, WIDTH, HEIGHT, (body("New body"),))
    write_ledger(run / "pages" / "p0001" / "blocks.json", new_ledger)
    assert _http(worksheet, "GET", "/api/queue")[0] == 409
    assert _http(worksheet, "POST", "/api/decision", _decision(initial, "accept-raw"))[0] == 409
    with pytest.raises(StaleQueue, match="ledger newer"):
        QueueWorksheet(run)
    assert queue_path(run).read_bytes() == saved and not decisions_path(run).exists()


def test_queue_drift_and_other_session_refused(run: Path) -> None:
    session = QueueWorksheet(run)
    other = QueueWorksheet(run)
    old = _get(other)
    assert _http(session, "POST", "/api/decision", _decision(_get(session), "accept-raw"))[0] == 200
    assert _http(other, "POST", "/api/decision", _decision(old, "mark-illegible"))[0] == 409
    reresolve(run)
    with pytest.raises(StaleQueue, match="Stale review queue"):
        QueueWorksheet(run)
    build_review_queue(run)
    queue = read_queue(queue_path(run))
    write_queue(queue_path(run), queue.model_copy(update={"entries": queue.entries[:-1]}))
    with pytest.raises(StaleQueue, match="Stale review queue"):
        QueueWorksheet(run)


def test_invalid_requests_do_not_write(run: Path) -> None:
    worksheet = QueueWorksheet(run)
    state = _get(worksheet)
    action = _decision(state, "enter-text", "two\nlines")
    assert _http(worksheet, "POST", "/api/decision", action)[0] == 400
    assert _http(worksheet, "POST", "/api/decision", {**action, "action": "clear"})[0] == 400
    assert _http(worksheet, "POST", "/api/decision", action, Origin="http://other")[0] == 403
    assert _http(worksheet, "GET", "/", Host="other")[0] == 403
    assert not decisions_path(run).exists()


@pytest.mark.parametrize("block_present", [True, False])
def test_orphaned_entry_can_be_reviewed_only_when_its_block_remains(
    run: Path, block_present: bool
) -> None:
    apply_review_decision(queue_path(run), 0, "accept-raw")
    reads = (body("A different reading"),) if block_present else ()
    new_ledger = assemble("p0001", 1, WIDTH, HEIGHT, reads)
    write_ledger(run / "pages" / "p0001" / "blocks.json", new_ledger)
    reresolve(run)
    build_review_queue(run)

    worksheet = QueueWorksheet(run)
    state = _get(worksheet)
    assert state["entry"]["priors"][0]["decision"] == "accept-raw"
    assert state["entry"]["block_present"] is block_present
    result, _, _ = _http(worksheet, "POST", "/api/decision", _decision(state, "mark-illegible"))
    assert result == (200 if block_present else 400)
    assert _get(QueueWorksheet(run))["pending"] == (0 if block_present else 1)


def test_open_command_takes_sample_and_port(run: Path, tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "sample.txt"
    entry = read_queue(queue_path(run)).entries[1]
    path.write_text(entry.entry_id, encoding="ascii")

    def serve(worksheet: QueueWorksheet, port: int) -> None:
        assert worksheet.run_dir == run and worksheet.indices == (1,) and port == 0
        raise KeyboardInterrupt

    monkeypatch.setattr(server, "serve", serve)
    result = CliRunner().invoke(
        book_app, ["review-queue", "open", str(run), "--sample", str(path), "--port", "0"]
    )
    assert result.exit_code == 0, result.output
