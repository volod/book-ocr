"""The comparison reads the finalized pilot acceptance record, and only the pages it accepted.

Before, an operator transcribed the acceptances into a hand-made ``accepts.json``: two records of
one decision, with nothing binding the scored reference bytes to the accepted ones.
"""

import json
from pathlib import Path

import yaml
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.pilot_review import (
    PILOT_ACCEPTANCE_VERSION,
    PILOT_REFERENCE_ACCEPTANCE,
    PilotPageAcceptance,
    PilotReferenceAcceptance,
)
from book_ocr.recovery.evaluation.compare.baseline.lane import write_baseline
from book_ocr.recovery.evaluation.metrics.reference.transcription import digest_pages
from tests.recovery.evaluation.compare.factory import page
from tests.recovery.evaluation.compare.test_comparison_config import _write_pages

_RUNNER = CliRunner()
_SHA = "c" * 64


def _acceptance(root: Path) -> Path:
    record = PilotReferenceAcceptance(
        schema_id=PILOT_REFERENCE_ACCEPTANCE,
        schema_version=PILOT_ACCEPTANCE_VERSION,
        source_sha256=_SHA,
        pilot_sha256=_SHA,
        predraft_sha256=_SHA,
        reference_sha256=digest_pages(root / "reference" / "pages"),
        agent_check_sha256=None,
        pages=[
            PilotPageAcceptance(
                pdf_page=1,
                reviewer="independent reviewer",
                accepted_at="2026-12-01T00:00:00+00:00",
                scan_sha256=_SHA,
                page_sha256=_SHA,
                revision=1,
                agent_check=None,
            )
        ],
    )
    path = root / "acceptance.json"
    path.write_text(record.model_dump_json(), encoding="utf-8")
    return path


def _compare(root: Path) -> tuple[int, str]:
    manifest = root / "manifest.yaml"
    manifest.write_text(
        yaml.safe_dump(
            {
                "language": "eng",
                "reference": "reference",
                "predraft": "predraft",
                "accepts": "acceptance.json",
                "citations": "baseline.citations.json",
                "class_counts": {"normal": 10},
            }
        ),
        encoding="utf-8",
    )
    result = _RUNNER.invoke(
        book_app,
        [
            "compare",
            str(manifest),
            "--out",
            str(root / "out.json"),
            "--config-out",
            str(root / "c.yaml"),
        ],
    )
    return result.exit_code, result.output


def test_the_finalized_acceptance_record_starts_the_comparison(tmp_path: Path) -> None:
    root = tmp_path / "pilot"
    _write_pages(root / "reference", [page("normal", 1, "hello")])
    _write_pages(root / "predraft", [page("normal", 1, "hello")])
    write_baseline(root, [(1, "hello")], language="eng", source="scan.pdf")
    _acceptance(root)
    code, output = _compare(root)
    assert code == 0, output
    assert json.loads((root / "out.json").read_text(encoding="utf-8"))["negative"] is True


def test_reference_bytes_the_record_did_not_accept_are_refused(tmp_path: Path) -> None:
    root = tmp_path / "pilot"
    _write_pages(root / "reference", [page("normal", 1, "hello")])
    _write_pages(root / "predraft", [page("normal", 1, "hello")])
    write_baseline(root, [(1, "hello")], language="eng", source="scan.pdf")
    _acceptance(root)
    edited = root / "reference" / "pages" / "p0001.json"
    edited.write_text(page("normal", 1, "hullo").model_dump_json(), encoding="utf-8")
    code, output = _compare(root)
    assert code == 2
    assert "not the ones the acceptance record accepted" in output


def test_a_predraft_formula_the_agent_check_repaired_does_not_stop_the_comparison(
    tmp_path: Path,
) -> None:
    """The pre-draft is the engines' unedited draft; only its character agreement is read."""
    from book_ocr.recovery.evaluation.metrics.reference.transcription import RefBlock, RefRegion

    root = tmp_path / "pilot"
    _write_pages(root / "reference", [page("normal", 1, "hello")])
    draft = page("normal", 1, "hello")
    broken = RefBlock(
        block_id="eq",
        kind="formula",
        region=RefRegion(x0=20, y0=20, x1=40, y1=30),
        reading_order=1,
        text="x =",
        latex="x = \\frac{",
    )
    _write_pages(root / "predraft", [draft.model_copy(update={"blocks": [*draft.blocks, broken]})])
    write_baseline(root, [(1, "hello")], language="eng", source="scan.pdf")
    _acceptance(root)
    code, output = _compare(root)
    assert code == 0, output


def test_a_winner_read_upright_writes_an_upright_profile() -> None:
    """The selected config reads turned pages the way the winning lane read them."""
    from dataclasses import replace as replace_lane

    from tests.recovery.evaluation.compare.factory import candidate, submission
    from tests.recovery.evaluation.compare.test_comparison import _baseline, _compare

    pages = [page("normal", 1, "abcd"), page("normal", 2, "abcd")]
    readings = [submission("book-ocr/reader", number, "abcd") for number in (1, 2)]
    lane = candidate("book-ocr/reader", "reader")
    _report, plain = _compare(pages, [lane], [*_baseline(pages, ["abxx", "abxx"]), *readings])
    _report, turned = _compare(
        pages,
        [replace_lane(lane, upright=True)],
        [*_baseline(pages, ["abxx", "abxx"]), *readings],
    )

    def flags(config: dict) -> set[object]:
        return {
            stage["params"].get("upright")
            for stage in config["stages"]
            if isinstance(stage, dict) and "engine" in stage.get("params", {})
        }

    assert flags(plain) == {None}
    assert flags(turned) == {True}
