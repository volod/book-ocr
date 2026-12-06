"""A frozen pilot checks the actual source and the published classification metadata."""

import hashlib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.recognition.classes.records import (
    read_classes,
    read_selection,
    write_classes,
    write_selection,
)
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.classes import ClassesStage
from book_ocr.recovery.stages.preprocess import SignalsStage
from book_ocr.recovery.stages.render import RenderStage

_RUNNER = CliRunner()


@pytest.fixture
def classified_run(scan_pdf: Path, out_root: Path) -> Path:
    stages = tuple(BookStageSpec(name=name) for name in ("render", "signals", "classes"))
    registry = StageRegistry((RenderStage(), SignalsStage(), ClassesStage()))
    return start_run(
        RunRequest(source=scan_pdf, pages="1-4", stages=stages), out_root, registry
    ).run_dir


def test_pilot_freeze_checks_source_coverage_and_signal_drift(
    classified_run: Path, scan_pdf: Path, tmp_path: Path
):
    frozen_path = tmp_path / "frozen.json"
    args = ["pilot-select", str(classified_run), "--size", "4"]
    result = _RUNNER.invoke(book_app, [*args, "--out", str(frozen_path)])
    assert result.exit_code == 0, result.output
    frozen_bytes = frozen_path.read_bytes()
    frozen = read_selection(frozen_path)
    assert frozen.source_sha256 == hashlib.sha256(scan_pdf.read_bytes()).hexdigest()
    result = _RUNNER.invoke(book_app, [*args, "--frozen", str(frozen_path)])
    assert result.exit_code == 0, result.output
    result = _RUNNER.invoke(book_app, [*args[:2], "--size", "1", "--frozen", str(frozen_path)])
    assert result.exit_code == 2 and "coverage" in result.output

    foreign = tmp_path / "foreign.json"
    write_selection(foreign, frozen.model_copy(update={"source_sha256": "b" * 64}))
    result = _RUNNER.invoke(book_app, [*args, "--frozen", str(foreign)])
    assert result.exit_code == 2 and "source_sha256" in result.output

    published = classified_run / "pages" / frozen.pages[0].page_id / "classes.json"
    record = read_classes(published)
    changed = record.signals.model_copy(update={"contrast": 0.999})
    write_classes(published, record.model_copy(update={"signals": changed}))
    out = tmp_path / "failed.json"
    result = _RUNNER.invoke(book_app, [*args, "--frozen", str(frozen_path), "--out", str(out)])
    assert result.exit_code == 2 and "frozen pilot differs in pages" in result.output
    assert not out.exists()
    assert (classified_run / "pilot/selection.json").read_bytes() == frozen_bytes


def test_pilot_refuses_a_class_record_from_another_pdf_page(classified_run: Path):
    published = classified_run / "pages/p0001/classes.json"
    write_classes(published, read_classes(classified_run / "pages/p0002/classes.json"))
    result = _RUNNER.invoke(book_app, ["pilot-select", str(classified_run)])
    assert result.exit_code == 2 and "record for p0001 (PDF page 1) names p0002" in result.output


def test_pilot_refuses_a_modified_source(classified_run: Path, scan_pdf: Path):
    with scan_pdf.open("ab") as stream:
        stream.write(b"\n% appended after classification\n")
    result = _RUNNER.invoke(book_app, ["pilot-select", str(classified_run)])
    assert result.exit_code == 2 and "refusing to mix pages of two documents" in result.output
    assert not (classified_run / "pilot/selection.json").exists()


def test_pilot_run_preflight_and_resume_manifest(
    classified_run, scan_pdf, tmp_path, monkeypatch
) -> None:
    import yaml

    from book_ocr.recovery.evaluation.compare.campaign import run as campaign
    from book_ocr.recovery.evaluation.compare.campaign.host import CampaignHooks, LaneRun
    from book_ocr.recovery.evaluation.compare.campaign.record import read_campaign
    from book_ocr.recovery.evaluation.survey.smoke import measure

    selection = _RUNNER.invoke(book_app, ["pilot-select", str(classified_run), "--size", "2"])
    assert selection.exit_code == 0, selection.output
    frozen = classified_run / "pilot/selection.json"
    out = tmp_path / "campaigns"
    args = [
        "pilot-run",
        str(scan_pdf),
        "--pilot",
        str(frozen),
        "--reuse-from",
        str(classified_run),
        "--out-root",
        str(out),
    ]
    monkeypatch.setattr(measure, "device_total_mb", lambda: 0)
    monkeypatch.setattr(
        campaign, "engine_problem", lambda engine: None if engine == "rapidocr" else "not installed"
    )
    monkeypatch.setattr(
        "book_ocr.cli.evaluation.pilot_run.check_request",
        lambda _request: type("Plan", (), {"errors": ["synthetic refusal"]})(),
    )
    refused = _RUNNER.invoke(book_app, [*args, "--dry-run"])
    assert refused.exit_code == 2 and "synthetic refusal" in refused.output
    monkeypatch.setattr(
        "book_ocr.cli.evaluation.pilot_run.check_request",
        lambda _request: type("Plan", (), {"errors": []})(),
    )
    dry_run = _RUNNER.invoke(book_app, [*args, "--dry-run"])
    assert dry_run.exit_code == 0 and "dry run" in dry_run.output and not out.exists()
    assert _RUNNER.invoke(book_app, ["pilot-run"]).exit_code == 2

    calls = []

    def start(request, out_root, run_dir, _run_id):
        calls.append(request)
        assert request.reuse_from == classified_run and out_root == out
        return LaneRun(run_dir, 1.0, [], [])

    def baseline(_scan, pages, language, dest):
        assert pages and language == "eng"
        return dest / "baseline.citations.json"

    monkeypatch.setattr(campaign, "extract_baseline", baseline)
    monkeypatch.setattr(
        campaign, "default_hooks", lambda: CampaignHooks(start, lambda: None, lambda _: None)
    )
    result = _RUNNER.invoke(book_app, args)
    assert result.exit_code == 0 and calls, result.output
    (bundle,) = out.iterdir()
    record = read_campaign(bundle / "campaign.json")
    assert record.baseline.status == "measured"
    assert not any(lane.status == "pending" for lane in record.lanes)

    monkeypatch.setenv("DATA_DIR", str(out.parent))
    resume = ["pilot-run", str(scan_pdf), "--resume", str(bundle), "--out-root", str(out)]
    missing = _RUNNER.invoke(book_app, [*resume, "--reference", "refs"])
    assert missing.exit_code == 2 and "manifest needs" in missing.output
    manifest = tmp_path / "compare.yaml"
    dumped = _RUNNER.invoke(
        book_app,
        [
            *resume,
            "--reference",
            "refs",
            "--predraft",
            "draft",
            "--accepts",
            "acceptance.json",
            "--manifest-out",
            str(manifest),
        ],
    )
    assert dumped.exit_code == 0, dumped.output
    payload = yaml.safe_load(manifest.read_text())
    assert payload["reference"] == "refs" and payload["language"] == "eng"
    assert len(calls) == sum(lane.status == "measured" for lane in record.lanes)
