"""Run the local PDF recognition comparison without selecting a release profile."""

import json
import logging
import platform
import shutil
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pymupdf

from book_ocr.recovery.evaluation.compare.baseline.lane import write_baseline
from book_ocr.recovery.evaluation.survey.envs import installed_env, tool_environment
from book_ocr.recovery.evaluation.survey.pdf_eval.checks import (
    measure_control,
    raster_prose_qualified,
)
from book_ocr.recovery.evaluation.survey.pdf_eval.inputs import (
    EvalPage,
    checked_pilot,
    materialize,
    write_json,
)
from book_ocr.recovery.evaluation.survey.pdf_eval.profile import run_profile
from book_ocr.recovery.evaluation.survey.pdf_eval.readings import (
    baseline_text,
    blocks_of,
    text_block,
)
from book_ocr.recovery.evaluation.survey.smoke.measure import run_measured
from book_ocr.recovery.pipeline.source import sha256_file
from book_ocr.recovery.recognition.engines.runners import RUNNERS_DIR
from book_ocr.support.pdf import clean_pdf_text, inspect_pdf, is_image_only_pdf

_LOG = logging.getLogger(__name__)
_TIMEOUT_S = 7200
_WORKER = RUNNERS_DIR / "pdf_recognition.py"
REPORT = "pdf-evaluation.json"
LANES = {
    "docling-tesseract": "pdf-docling",
    "docling-rapidocr": "pdf-docling",
    "docling-region": "pdf-docling",
    "unstructured-hi_res": "pdf-unstructured",
    "unstructured-ocr_only": "pdf-unstructured",
    "markitdown": "pdf-markitdown",
    "baseline": "pdf-docling",
    "standalone": "mineru",
}
_CONTROLS_ONLY = {"markitdown", "docling-region"}


def _version(*args: str) -> str | None:
    if shutil.which(args[0]) is None:
        return None
    result = subprocess.run(args, capture_output=True, timeout=10, check=False, text=True)
    lines = (result.stdout or result.stderr).splitlines()
    return lines[0] if result.returncode == 0 and lines else None


def _model_hashes(models: Path) -> dict[str, str]:
    return {
        path.relative_to(models).as_posix(): sha256_file(path)
        for path in sorted(models.rglob("*"))
        if path.is_file() and ".cache" not in path.relative_to(models).parts
    }


def _worker_env(data_dir: Path) -> dict[str, str]:
    return {
        **tool_environment(data_dir),
        "HF_HUB_OFFLINE": "1",
        "UV_OFFLINE": "1",
        "MINERU_MODEL_SOURCE": "huggingface",
        "DATA_DIR": str(data_dir),
        "OMP_NUM_THREADS": "4",
    }


def raw_page(directory: Path, name: str) -> dict[str, Any]:
    path = directory / f"{name}.json"
    if not path.is_file():
        return {"status": "missing", "errors": ["worker wrote no result"]}
    payload: dict[str, Any] = json.loads(path.read_text(encoding="ascii"))
    return payload


def _reading_status(raw: dict[str, Any], has_text: bool) -> str:
    status = str(raw["status"])
    return "empty" if status == "success" and not has_text else status


def _page_row(raw: dict[str, Any], page: EvalPage) -> dict[str, Any]:
    blocks = blocks_of(raw, page.width, page.height)
    return {
        **page.manifest_row(),
        "status": _reading_status(raw, any(block.text.strip() for block in blocks)),
        "seconds": raw.get("seconds"),
        "settings": raw.get("settings", {}),
        "errors": raw.get("errors", []),
        "fallbacks": raw.get("fallbacks", []),
        "blocks": len(blocks),
        "mapped_blocks": sum(block.region is not None for block in blocks),
        "mapped_text_blocks": sum(bool(block.region and block.text.strip()) for block in blocks),
        "table_grids": sum(block.table is not None for block in blocks),
        "text_chars": sum(len(block.text) for block in blocks),
    }


def _baseline_rows(directory: Path, pages: list[EvalPage], source: Path) -> dict[str, Any]:
    raw = raw_page(directory, "subset")
    texts = raw.get("pages", {})
    readings = [
        (page.number, clean_pdf_text(texts.get(str(idx), ""))) for idx, page in enumerate(pages, 1)
    ]
    if texts:
        write_baseline(directory, readings, language="eng", source=source.name)
    visible = [baseline_text(body) for _, body in readings]
    fallbacks = raw.get("fallbacks", [])
    errors = raw.get("errors", [])
    return {
        "attempts": raw.get("attempts", []),
        "errors": errors,
        "seconds": raw.get("seconds"),
        # Docling reports an index within the OCR batch on this warning.
        "ocr_batch_fallbacks": [
            {"batch_page": row["page"], "kind": row["kind"]}
            for row in fallbacks
            if row["kind"] == "ocr_without_osd"
        ],
        "pages": [
            {
                **page.manifest_row(),
                "status": _reading_status(raw, bool(body)),
                "text_chars": len(body),
                "errors": [
                    error
                    for error in errors
                    if isinstance(error, dict) and error.get("page_no") == index
                ],
                "fallbacks": [
                    row
                    for row in fallbacks
                    if row["kind"] != "ocr_without_osd" and row["page"] == index
                ],
            }
            for index, (page, body) in enumerate(zip(pages, visible, strict=True), 1)
        ],
    }


def _controls(directory: Path, controls: list[EvalPage], baseline: bool) -> dict[str, Any]:
    results = {}
    for item in controls:
        raw = raw_page(directory, item.id)
        blocks = (
            text_block(baseline_text(raw.get("pages", {}).get("1", "")), read_tables=True)
            if baseline
            else blocks_of(raw, item.width, item.height)
        )
        results[item.id] = {
            "status": _reading_status(raw, any(block.text.strip() for block in blocks)),
            "errors": raw.get("errors", []),
            "attempts": raw.get("attempts", []),
            "fallbacks": raw.get("fallbacks", []),
            "settings": raw.get("settings", {}),
            "seconds": raw.get("seconds"),
            **measure_control(blocks, item.id),
        }
    return results


def _run_worker(
    lane: str,
    python: Path,
    directory: Path,
    env: dict[str, str],
    models: Path,
    controls: list[EvalPage],
    pages: list[EvalPage],
    subset: EvalPage,
    source: Path,
) -> dict[str, Any]:
    inputs = (
        controls
        if lane in _CONTROLS_ONLY
        else [*controls, *(pages if lane != "baseline" else [subset])]
    )
    request = directory / "request.json"
    write_json(
        request,
        {
            "docling_models": str(models),
            "inputs": [
                {
                    **item.request(directory),
                    "force": lane == "baseline" and is_image_only_pdf(inspect_pdf(item.pdf)),
                }
                for item in inputs
            ],
        },
    )
    usage = run_measured(
        [str(python), "-I", str(_WORKER), lane, str(request)],
        cwd=directory,
        env={
            **env,
            "DOCLING_ARTIFACTS_PATH": str(models),
            "CUDA_VISIBLE_DEVICES": "",
        },
        timeout_s=_TIMEOUT_S,
        log_path=directory / "worker.log",
        baseline_mb=None,
    )
    checks = _controls(directory, controls, lane == "baseline")
    results: dict[str, Any] = {"usage": asdict(usage), "controls": checks}
    if lane == "baseline":
        results.update(_baseline_rows(directory, pages, source))
    elif lane not in _CONTROLS_ONLY:
        rows = [_page_row(raw_page(directory, page.id), page) for page in pages]
        results["pages"] = rows
        results["qualified"] = (
            checks["raster"]["status"] == "success"
            and raster_prose_qualified(checks["raster"])
            and all(row["status"] == "success" and row["mapped_text_blocks"] > 0 for row in rows)
        )
    return results


def run_pdf_evaluation(
    source: Path,
    pilot: Path,
    profile: Path,
    directory: Path,
    data_dir: Path,
    *,
    lanes: tuple[str, ...] = tuple(LANES),
) -> Path:
    """Check the frozen source, run engines serially, and preserve raw results and provenance."""
    source, profile, directory, data_dir = (
        path.resolve() for path in (source, profile, directory, data_dir)
    )
    selection = checked_pilot(source, pilot)
    if not profile.is_file():
        raise ValueError(f"no profile at {profile}")
    if not lanes or len(set(lanes)) != len(lanes) or set(lanes) - LANES.keys():
        raise ValueError(f"expected unique lanes from {', '.join(LANES)}")
    directory.mkdir(parents=True, exist_ok=False)
    controls, pages, subset = materialize(source, selection, directory / "inputs")
    shutil.copyfile(pilot, directory / "pilot-selection.json")
    models = data_dir / "cache" / "book-survey" / "pdf-docling-models"
    payload: dict[str, Any] = {
        "source_sha256": selection.source_sha256,
        "date_utc": datetime.now(UTC).isoformat(),
        "platform": platform.platform(),
        "versions": {
            "pymupdf": pymupdf.VersionBind,
            "tesseract": _version("tesseract", "--version"),
            "poppler": _version("pdftoppm", "-v"),
        },
        "pages": [page.manifest_row() for page in pages],
        "docling_artifacts": _model_hashes(models),
        "lanes": {},
    }
    report = directory / REPORT
    env = _worker_env(data_dir)
    write_json(report, payload)
    for lane in lanes:
        _LOG.info("PDF evaluation: %s", lane)
        target = directory / lane
        target.mkdir()
        installed = installed_env(data_dir, LANES[lane])
        if installed is not None and installed.freeze.is_file():
            shutil.copyfile(installed.freeze, target / installed.freeze.name)
        if lane == "standalone":
            result = run_profile(source, pages, profile, target, env, _TIMEOUT_S)
        elif installed is None or not installed.freeze.is_file():
            result = {"error": f"missing frozen environment {LANES[lane]}"}
        else:
            result = _run_worker(
                lane, installed.python, target, env, models, controls, pages, subset, source
            )
        payload["lanes"][lane] = result
        write_json(report, payload)
    return report
