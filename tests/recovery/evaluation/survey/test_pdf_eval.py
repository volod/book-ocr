"""PDF controls and the saved evaluation run without third-party recognition engines."""

import json
import subprocess
import sys
from pathlib import Path

import pymupdf
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.classes import PilotSelection
from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.evaluation.compare.baseline.lane import write_baseline
from book_ocr.recovery.evaluation.metrics.reference.transcription import digest_pages
from book_ocr.recovery.evaluation.survey.envs import FREEZE_NAME, env_dir
from book_ocr.recovery.evaluation.survey.pdf_eval import run as pdf_eval
from book_ocr.recovery.evaluation.survey.pdf_eval.checks import (
    measure_control,
    raster_prose_qualified,
)
from book_ocr.recovery.evaluation.survey.pdf_eval.inputs import write_json
from book_ocr.recovery.evaluation.survey.pdf_eval.readings import blocks_of
from book_ocr.recovery.evaluation.survey.smoke.measure import Usage
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.pipeline.source import sha256_file
from book_ocr.recovery.recognition.engines.runners import RUNNERS_DIR
from book_ocr.testing.pdf_recognition import COLUMN_ORDER, LINES, TABLE, TABLE_BOX, write_controls


def _survey(*args):
    return CliRunner().invoke(book_app, ["survey", *(str(arg) for arg in args)])


def test_controls_preserve_the_same_visible_content_with_distinct_pdf_encodings(tmp_path):
    inputs = write_controls(tmp_path)
    for form, columns, images in (
        ("native", {"left", "right"}, 0),
        ("raster", set(), 1),
        ("mixed", {"left"}, 2),
    ):
        with pymupdf.open(inputs[form]) as doc:
            native = doc[0].get_text()
            assert len(doc[0].get_image_info()) == images
        assert {line.column for line in LINES if line.text in native} == columns
        assert ("Pitch" in native) == (form == "native")


def _element(kind, text, box, **metadata):
    return {
        "type": kind,
        "text": text,
        "metadata": {
            "coordinates": {
                "system": "PixelSpace",
                "layout_width": 1224,
                "layout_height": 1584,
                "points": [[box.x0 * 2, box.y0 * 2], [box.x1 * 2, box.y1 * 2]],
            },
            **metadata,
        },
    }


def _elements(order=COLUMN_ORDER):
    html = (
        "<table>"
        + "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in TABLE)
        + "</table>"
    )
    return [
        *[_element("NarrativeText", LINES[i].text, LINES[i].box) for i in order],
        _element(
            "Table", " ".join(cell for row in TABLE for cell in row), TABLE_BOX, text_as_html=html
        ),
    ]


def test_control_metrics_detect_interleaving_duplication_and_unmapped_regions():
    raw = {"elements": _elements()}
    checks = measure_control(blocks_of(raw, 612, 792), "mixed")
    assert checks["table_exact"] and checks["table_similarity"] == 1
    assert checks["lines"]["left-165"] == {
        "source": "native",
        "copies": 1,
        "iou": 1,
        "mapped": True,
    }
    assert checks["lines"]["right-165"]["source"] == "raster"
    assert raster_prose_qualified(checks)

    raw["elements"] = _elements(range(len(LINES)))
    raw["elements"][0]["metadata"]["coordinates"]["system"] = "unknown"
    raw["elements"].append(raw["elements"][1])
    checks = measure_control(blocks_of(raw, 612, 792), "raster")
    assert checks["order_agreement"] == 5 / 6
    assert not checks["lines"]["left-165"]["mapped"]
    assert checks["lines"]["right-165"]["copies"] == 2
    assert not raster_prose_qualified(checks)


def test_text_layer_table_can_match_the_grid_without_a_source_box():
    header, *rows = TABLE
    markdown = "\n".join(" | ".join(row) for row in [header, ("---", "---", "---"), *rows])
    checks = measure_control(blocks_of({"text": markdown}, 612, 792), "native")
    assert checks["table_grid_exact"] and checks["table_similarity"] == 1.0
    assert checks["table_iou"] == 0.0 and not checks["table_exact"]


def _frozen(scan_pdf: Path, out_root: Path) -> Path:
    stages = tuple(BookStageSpec(name=name) for name in ("render", "signals", "classes"))
    run = start_run(RunRequest(source=scan_pdf, pages="1", stages=stages), out_root)
    result = CliRunner().invoke(book_app, ["pilot-select", str(run.run_dir), "--size", "1"])
    assert result.exit_code == 0, result.output
    return run.run_dir / "pilot" / "selection.json"


def _fake_worker(argv, **kwargs):
    assert argv[1] == "-I"
    assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
    assert kwargs["env"]["DO_NOT_TRACK"] == "1"
    request = json.loads(Path(argv[-1]).read_bytes())
    for item in request["inputs"]:
        if item["id"] == "mixed":
            continue  # a worker that wrote no result
        write_json(
            Path(item["out"]), {"status": "success", "elements": _elements(), "seconds": 0.1}
        )
    return Usage(0.3, 64.0, None, None, 0, False, "")


def test_text_layer_worker_can_run_without_the_book_ocr_dependencies(tmp_path):
    worker = RUNNERS_DIR / "pdf_recognition.py"
    out = tmp_path / "native.json"
    request = tmp_path / "request.json"
    write_json(
        request,
        {
            "docling_models": str(tmp_path),
            "inputs": [{"id": "native", "pdf": "synthetic.pdf", "out": str(out)}],
        },
    )
    bootstrap = """
import runpy
import sys
from types import ModuleType, SimpleNamespace

class MarkItDown:
    def __init__(self, *, enable_plugins):
        assert not enable_plugins

    def convert_local(self, path):
        return SimpleNamespace(text_content="Native text")

module = ModuleType("markitdown")
module.MarkItDown = MarkItDown
sys.modules[module.__name__] = module
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", bootstrap, str(worker), "markitdown", str(request)],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(out.read_bytes())
    assert payload["status"] == "success" and payload["text"] == "Native text"


def _installed(data_dir: Path) -> None:
    path = env_dir(data_dir, "pdf-unstructured")
    (path / "bin").mkdir(parents=True)
    (path / "bin" / "python").touch()
    (path / FREEZE_NAME).write_text("fixture-engine==1\n", encoding="ascii")


def _acceptance(reference, pilot, page):
    return {
        "schema_id": "book-ocr.pilot-acceptance",
        "schema_version": "1.1.0",
        "source_sha256": pilot.source_sha256,
        "pilot_sha256": "a" * 64,
        "predraft_sha256": "b" * 64,
        "reference_sha256": digest_pages(reference / "pages"),
        "agent_check_sha256": None,
        "pages": [
            {
                "pdf_page": 1,
                "reviewer": "Example",
                "accepted_at": "2026-11-28T10:00:00Z",
                "scan_sha256": "c" * 64,
                "page_sha256": sha256_file(page),
                "revision": 1,
                "agent_check": None,
            }
        ],
    }


def _score_fixture(manifest: dict, frozen: Path, tmp: Path):
    page = manifest["pages"][0]
    reference = tmp / "reference"
    file = reference / "pages" / "p0001.json"
    source = PilotSelection.model_validate_json(frozen.read_bytes())
    write_json(
        file,
        {
            "pdf_page": 1,
            "page_class": source.pages[0].represents,
            "width": page["width"],
            "height": page["height"],
            "printed_page": None,
            "blocks": [
                {
                    "block_id": "body",
                    "kind": "body",
                    "region": {"x0": 10, "y0": 10, "x1": 100, "y1": 30},
                    "reading_order": 0,
                    "text": "baseline sample",
                }
            ],
        },
    )
    acceptance = tmp / "acceptance.json"
    record = _acceptance(reference, source, file)
    write_json(acceptance, record)
    controls = tmp / "controls-evaluation"
    write_baseline(controls / "baseline", [(1, "baseline sample")], language="eng", source="a.pdf")
    write_json(
        controls / pdf_eval.REPORT,
        {**manifest, "lanes": {"baseline": {"pages": [{"pdf_page": 1, "status": "success"}]}}},
    )
    (controls / "pilot-selection.json").write_bytes(frozen.read_bytes())
    return reference, acceptance, record, controls


def test_pdf_evaluation_reports_saved_worker_outputs_and_score_requires_matching_accepts(
    scan_pdf, out_root, tmp_path, monkeypatch
):
    frozen = _frozen(scan_pdf, out_root)
    _installed(tmp_path)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(pdf_eval, "run_measured", _fake_worker)
    profile = tmp_path / "profile.yaml"
    profile.write_text("stages: []\n", encoding="ascii")
    output = tmp_path / "evaluation"
    args = [
        scan_pdf,
        "--pilot",
        frozen,
        "--profile",
        profile,
        "--out",
        output,
        "--lanes",
        "unstructured-hi_res,markitdown",
    ]

    wrong = tmp_path / "wrong.pdf"
    wrong.write_bytes(scan_pdf.read_bytes() + b"\n")
    refused = _survey("pdf-evaluate", wrong, *args[1:])
    assert refused.exit_code == 2 and "does not match" in refused.output and not output.exists()

    result = _survey("pdf-evaluate", *args)
    assert result.exit_code == 0, result.output
    report = json.loads((output / pdf_eval.REPORT).read_bytes())
    lane = report["lanes"]["unstructured-hi_res"]
    assert lane["usage"]["peak_rss_mb"] == 64.0
    assert lane["controls"]["mixed"]["status"] == "missing"
    assert lane["qualified"] and lane["pages"][0]["mapped_blocks"] == 5
    assert "missing frozen environment" in report["lanes"]["markitdown"]["error"]
    assert (output / "unstructured-hi_res" / FREEZE_NAME).is_file()
    assert _survey("pdf-evaluate", *args).exit_code == 2

    reference, acceptance, record, controls = _score_fixture(report, frozen, tmp_path)
    score = tmp_path / "scores.json"
    score_args = [
        output,
        "--reference",
        reference,
        "--acceptance",
        acceptance,
        "--out",
        score,
        "--controls-from",
        controls,
    ]
    refused = _survey("pdf-score", *score_args)
    assert refused.exit_code == 2 and "different frozen pilot" in refused.output
    record["pilot_sha256"] = sha256_file(frozen)
    accepted_page = record["pages"][0]
    actual_digest = accepted_page["page_sha256"]
    accepted_page["page_sha256"] = "a" * 64
    write_json(acceptance, record)
    refused = _survey("pdf-score", *score_args)
    assert refused.exit_code == 2 and "exact reference file" in refused.output

    accepted_page["page_sha256"] = actual_digest
    write_json(acceptance, record)
    (controls / "pilot-selection.json").write_bytes(frozen.read_bytes() + b"\n")
    refused = _survey("pdf-score", *score_args)
    assert refused.exit_code == 2 and "different frozen pilot" in refused.output
    (controls / "pilot-selection.json").write_bytes(frozen.read_bytes())

    result = _survey("pdf-score", *score_args)
    assert result.exit_code == 0, result.output
    scores = json.loads(score.read_bytes())
    assert {lane["lane"] for lane in scores["scores"]["lanes"]} == {
        "existing-pdf",
        "unstructured-hi_res",
    }
    pair = next(iter(scores["paired_margins"]["unstructured-hi_res"].values()))
    assert pair["character_error_rate"]["paired_pages"] == 1
    assert pair["character_error_rate"]["direction"] == "loss"
