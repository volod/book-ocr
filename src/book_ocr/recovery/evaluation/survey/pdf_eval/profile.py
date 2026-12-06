"""The current standalone profile control, driven through the normal recovery command."""

import shutil
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from book_ocr.recovery.evaluation.compare.campaign.lane_config import pages_spec
from book_ocr.recovery.evaluation.survey.pdf_eval.inputs import EvalPage
from book_ocr.recovery.evaluation.survey.smoke.measure import device_used_reader, run_measured
from book_ocr.recovery.ledger.manifest import read_manifest


def run_profile(
    source: Path,
    pages: list[EvalPage],
    profile: Path,
    directory: Path,
    env: dict[str, str],
    timeout_s: float,
) -> dict[str, Any]:
    """Run the normal recovery entry point on the same PDF pages and report its stage states."""
    config = directory / "profile.yaml"
    shutil.copyfile(profile, config)
    argv = [
        sys.executable,
        "-c",
        "from book_ocr.cli import main; raise SystemExit(main())",
        "run",
        str(source),
        "--config",
        str(config),
        "--pages",
        pages_spec([p.number for p in pages]),
        "--out-dir",
        str(directory / "runs"),
    ]
    read_device = device_used_reader()
    usage = run_measured(
        argv,
        cwd=directory,
        env=env,
        timeout_s=timeout_s,
        log_path=directory / "worker.log",
        baseline_mb=read_device() if read_device is not None else None,
    )
    runs = list((directory / "runs").glob("*/"))
    manifest = read_manifest(runs[0]) if len(runs) == 1 else None
    indexed = {page.pdf_page: page for page in manifest.pages} if manifest else {}
    return {
        "usage": asdict(usage),
        "run": runs[0].relative_to(directory).as_posix() if len(runs) == 1 else None,
        "pages": [
            {
                **page.manifest_row(),
                "stages": [stage.model_dump(mode="json") for stage in indexed[page.number].stages]
                if page.number in indexed
                else [],
            }
            for page in pages
        ],
    }
