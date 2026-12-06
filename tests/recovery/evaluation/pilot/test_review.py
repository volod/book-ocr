"""A draft, an acceptance, and the score input stay distinct across restarts."""

import json
from pathlib import Path

import pytest

from book_ocr.recovery.evaluation.metrics.layout.geometry import Box
from book_ocr.recovery.evaluation.metrics.reference.transcription import (
    digest_pages,
    load_reference,
    verify_reference_digest,
)
from book_ocr.recovery.evaluation.metrics.submission import HypBlock, PageSubmission
from book_ocr.recovery.evaluation.pilot.merge import merge_readings
from book_ocr.recovery.evaluation.pilot.prepare import write_json
from book_ocr.recovery.evaluation.pilot.session import Review, SaveRequest, StaleRevision
from book_ocr.recovery.evaluation.pilot.worksheet.server import WorksheetHandler
from book_ocr.recovery.pipeline.source import sha256_file
from tests.helpers.worksheet_http import worksheet_request
from tests.paths import REFERENCE_FIXTURE


def _block(block_id: str, text: str, box: Box, order: int) -> HypBlock:
    return HypBlock(block_id, "body", box, order, text, None, None, None, None)


def test_merge_flags_disagreements_and_keeps_alternate_only_blocks() -> None:
    layout = PageSubmission(
        "private-layout",
        1,
        (_block("same-id", "A 5", Box(10, 10, 30, 50), 0),),
        False,
    )
    alternate = PageSubmission(
        "private-line",
        1,
        (
            _block("same-id", "A S", Box(12, 12, 28, 17), 0),
            _block("extra", "Missing heading", Box(2, 2, 25, 8), 1),
        ),
        False,
    )
    blocks, notes, items = merge_readings(layout, alternate, 100.0)
    assert [item["block_ids"] for item in items] == [[b["block_id"]] for b in blocks]
    assert [b["text"] for b in blocks] == ["Missing heading", "A 5"]
    assert [n["block_id"] for n in notes] == [b["block_id"] for b in blocks]
    assert notes[0]["flags"] == ["No region owns this line."]
    assert notes[1]["flags"] == ["Text differs.", "Block boundaries differ."]
    assert notes[1]["alternate"][0]["text"] == "A S"
    assert "private-" not in json.dumps((blocks, notes))


@pytest.fixture
def review_root(tmp_path: Path) -> Path:
    fixture = REFERENCE_FIXTURE / "pages" / "p0001.json"
    draft = json.loads(fixture.read_bytes())
    scan = tmp_path / "scans" / "p0001.png"
    scan.parent.mkdir()
    scan.write_bytes(b"synthetic scan sentinel")
    pages = tmp_path / "predraft" / "pages"
    write_json(pages / "p0001.json", draft)
    write_json(
        tmp_path / "review.json",
        {
            "schema_id": "book-ocr.pilot-review",
            "schema_version": "1.0.0",
            "source_sha256": "a" * 64,
            "pilot_sha256": "b" * 64,
            "predraft_sha256": digest_pages(pages),
            "pages": [
                {
                    "id": "p0001",
                    "number": draft["pdf_page"],
                    "page_class": draft["page_class"],
                    "orientation": 0,
                    "scan_sha256": sha256_file(scan),
                    "notes": [],
                }
            ],
        },
    )
    return tmp_path


def test_agent_verifier_reports_an_older_block_list_bundle(review_root: Path) -> None:
    with pytest.raises(ValueError, match="pre-draft is not a version 2 reference page"):
        Review(review_root).verify_agent_checks()


def test_resume_accept_and_export_revision_bound_to_scan(review_root: Path) -> None:
    review = Review(review_root)
    original = review.earlier_page("p0001", 0)
    edited = {**original, "printed_page": "58"}
    assert review.save("p0001", SaveRequest(page=edited, reviewer="Ada", accept=False, base=0)) == 1
    reopened = Review(review_root)
    assert reopened.worksheet("p0001")["page"] == edited
    with pytest.raises(StaleRevision):
        reopened.save("p0001", SaveRequest(page=original, reviewer="Ada", accept=False, base=0))
    with pytest.raises(ValueError, match="awaiting acceptance"):
        reopened.finalize()

    reopened.save("p0001", SaveRequest(page=edited, reviewer="Ada", accept=True, base=1))
    output = reopened.finalize()
    assert reopened.finalize() == output
    assert reopened.earlier_page("p0001", 0) == original
    assert load_reference(output)[0].printed_page == "58"
    record = output / "acceptance.json"
    assert json.loads(record.read_bytes())["pages"][0]["reviewer"] == "Ada"
    verify_reference_digest(output, record, reopened.manifest.source_sha256)
    write_json(output / "pages" / "p0001.json", original)
    with pytest.raises(ValueError, match="differs from the reference checksum"):
        verify_reference_digest(output, record, reopened.manifest.source_sha256)


def test_acceptance_requires_parseable_formulas_and_the_same_scan(review_root: Path) -> None:
    review = Review(review_root)
    edited = review.earlier_page("p0001", 0)
    formula = next(b for b in edited["blocks"] if b["kind"] == "formula")
    formula["latex"] = r"\frac{1}{"
    request = SaveRequest(page=edited, reviewer="Ada", accept=True, base=0)
    with pytest.raises(ValueError, match="latex does not parse"):
        review.save("p0001", request)
    review.scan("p0001").write_bytes(b"wrong scan")
    with pytest.raises(ValueError, match="scan checksum changed"):
        review.save("p0001", request)
    assert review.worksheet("p0001")["version"] == 0


def _worksheet_request(review: Review, method: str, path: str, body=None, **headers):
    return worksheet_request(WorksheetHandler, {"review": review}, method, path, body, **headers)


def test_worksheet_http_reads_assets_and_saves_revisions(review_root: Path) -> None:
    review = Review(review_root)
    for path, expected in (
        ("/", b"text/html"),
        ("/worksheet.css", b"text/css"),
        ("/worksheet.js", b"text/javascript"),
        ("/scan/p0001", b"image/png"),
        ("/api/pages", b"application/json"),
        ("/api/page/p0001?version=0", b"application/json"),
    ):
        code, head, body = _worksheet_request(review, "GET", path)
        assert code == 200 and expected in head and body
        assert b"Cache-Control: no-store" in head
    code, _, body = _worksheet_request(review, "GET", "/api/page/p0001")
    revision = {"page": json.loads(body)["page"], "reviewer": "Ada", "base": 0, "accept": True}
    assert code == 200
    assert _worksheet_request(review, "POST", "/api/page/p0001", revision)[::2] == (
        200,
        b'{"version": 1}',
    )
    assert review.status()[0]["accepted"]
    assert _worksheet_request(review, "POST", "/api/page/p0001", revision)[0] == 409


@pytest.mark.parametrize(
    ("method", "path", "header", "expected"),
    [
        ("GET", "/", {"Host": "wrong"}, 403),
        ("GET", "/", {"Origin": "http://wrong"}, 403),
        ("GET", "/api/page/missing", {}, 404),
        ("GET", "/api/page/p0001?version=text", {}, 400),
        ("GET", "/missing", {}, 404),
        ("POST", "/missing", {}, 400),
        ("POST", "/api/page/p0001", {}, 400),
        ("POST", "/api/page/p0001", {"Content-Length": "999999999"}, 400),
        ("POST", "/api/page/p0001", {"Content-Type": "text/plain"}, 400),
    ],
)
def test_worksheet_http_refuses_invalid_requests(review_root, method, path, header, expected):
    assert _worksheet_request(Review(review_root), method, path, **header)[0] == expected


def test_pilot_review_cli_status_open_and_finalize(review_root: Path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from book_ocr.cli import book_app
    from book_ocr.recovery.evaluation.pilot.worksheet import server

    def serve(review, port):
        assert review.root == review_root and port == 0
        raise KeyboardInterrupt

    monkeypatch.setattr(server, "serve", serve)
    runner = CliRunner()
    status = runner.invoke(book_app, ["pilot-review", "status", str(review_root)])
    assert status.exit_code == 0 and "0/1 pilot pages accepted" in status.output
    opened = runner.invoke(book_app, ["pilot-review", "open", str(review_root), "--port", "0"])
    assert opened.exit_code == 0, opened.output
    finalize = ["pilot-review", "finalize", str(review_root)]
    pending = runner.invoke(book_app, finalize)
    assert pending.exit_code == 2 and "awaiting acceptance" in pending.output
    review = Review(review_root)
    review.save(
        "p0001",
        SaveRequest(page=review.earlier_page("p0001", 0), reviewer="Ada", accept=True, base=0),
    )
    assert runner.invoke(book_app, finalize).exit_code == 0


def test_pilot_review_prepare_paths_and_errors(tmp_path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from book_ocr.cli import book_app
    from book_ocr.recovery.evaluation.pilot import prepare

    primary = tmp_path / "primary"
    alternate = tmp_path / "alternate"
    override = tmp_path / "override"
    args = [
        "pilot-review",
        "prepare",
        "--source",
        "scan.pdf",
        "--pilot",
        "pilot.json",
        "--primary",
        str(primary),
        "--alternate",
        str(alternate),
        "--alternate-override",
        str(override),
        "--alternate-engine",
        "line",
    ]

    def draft(request, target):
        assert request.source == Path("scan.pdf")
        assert request.pilot == Path("pilot.json")
        assert request.alternate_override == override
        assert (request.primary_engine, request.alternate_engine) == (None, "line")
        assert target == primary / "pilot" / "reference-review"

    monkeypatch.setattr(prepare, "prepare", draft)
    result = CliRunner().invoke(book_app, args)
    assert result.exit_code == 0 and "reference-review" in result.output

    def missing(_request, target):
        assert target == tmp_path
        raise ValueError("invalid draft inputs")

    monkeypatch.setattr(prepare, "prepare", missing)
    refused = CliRunner().invoke(book_app, [*args, "--output", str(tmp_path)])
    assert refused.exit_code == 2 and "invalid draft inputs" in refused.output
