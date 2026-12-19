"""Exercise the merge-scan entry point with stand-in commands: order, output, and resume."""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.io import queue_path
from book_ocr.testing.review_run import body, write_run

_MAKE_STATE = frozenset({"MAKELEVEL", "MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES"})
_FAKE_BOOK_OCR = """test "$1" = scan-merge
out=""
dry=0
previous=""
for argument in "$@"; do
  if [[ "$previous" = --out ]]; then out="$argument"; fi
  if [[ "$argument" = --dry-run ]]; then dry=1; fi
  previous="$argument"
done
echo "inputs: $*"
if [[ "$dry" = 1 ]]; then
  echo planned
else
  mkdir -p "$out/runs/merged-run"
  touch "$out/runs/merged-run/config.json"
  echo recovered
fi"""
_FAKE_MAKE = """printf '%s\\n' "$*"
if [[ "$1" = book-ocr-review-queue ]]; then
  run_dir="${2#BOOK_RUN=}"
  mkdir -p "$run_dir/review"
  cp "$FIXTURE_QUEUE" "$run_dir/review/queue.json"
fi"""


def _executable(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/bash\nset -euo pipefail\n{text}\n", encoding="ascii")
    path.chmod(0o755)


def _workspace(tmp_path: Path) -> dict[str, str]:
    repo = Path(__file__).resolve().parents[2]
    for relative in (
        "scripts/multi-scan/merge.sh",
        "scripts/multi-scan/agent-recheck.sh",
        "scripts/quick-start/finish.sh",
        "scripts/shared/common.sh",
    ):
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / relative, destination)
    fixture_run = write_run(tmp_path / "fixture", body("Synthetic text"), image=False)
    build_review_queue(fixture_run)
    for name in ("worn", "clean"):
        (tmp_path / "results" / name).mkdir(parents=True)
    _executable(tmp_path / ".venv/bin/python", f'exec {shlex.quote(sys.executable)} "$@"')
    _executable(tmp_path / ".venv/bin/book-ocr", _FAKE_BOOK_OCR)
    _executable(tmp_path / "bin/make", _FAKE_MAKE)
    inherited = {key: value for key, value in os.environ.items() if key not in _MAKE_STATE}
    return inherited | {
        "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}",
        "PROJECT_ROOT": str(tmp_path),
        "DATA_DIR": str(tmp_path / "data"),
        "FIXTURE_QUEUE": str(queue_path(fixture_run)),
    }


def _merge(tmp_path: Path, env: dict[str, str], *results: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(tmp_path / "scripts/multi-scan/merge.sh"), *results],
        cwd=tmp_path,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def test_merge_scan_plans_recovers_and_publishes_in_order(tmp_path: Path) -> None:
    env = _workspace(tmp_path)
    results = [str(tmp_path / "results" / name) for name in ("worn", "clean")]
    result = _merge(tmp_path, env, *results)

    assert result.returncode == 0, result.stderr
    (out,) = (tmp_path / "data/book-ocr").glob("merge-scan.*")
    output = result.stdout
    assert f"inputs: scan-merge --in {results[0]} --in {results[1]} --out {out}" in output
    steps = ["planned", "recovered", "book-ocr-structure ", "book-ocr-render ", "book-ocr-package "]
    positions = [output.index(step) for step in steps]
    assert positions == sorted(positions)
    assert f"BOOK_PACKAGE={out / 'knowledge.zip'}" in output
    assert (
        "[merge-scan] Finished. Citation: " in output and "[merge-scan] Local artifacts" in output
    )
    assert output.index("book-ocr-identify ") < output.index("book-ocr-render ")
    assert (out / "merge-scan.log").read_text(encoding="ascii") == output

    env["SCAN_OUT"] = str(out)
    again = _merge(tmp_path, env, *results)
    assert again.returncode == 0, again.stderr
    assert f"rerun with SCAN_OUT={out}" in again.stdout
    assert len(list((tmp_path / "data/book-ocr").glob("merge-scan.*"))) == 1


def test_merge_scan_refuses_too_few_or_missing_results(tmp_path: Path) -> None:
    env = _workspace(tmp_path)
    one = _merge(tmp_path, env, str(tmp_path / "results/worn"))
    assert one.returncode == 2 and "Usage:" in one.stderr

    missing = _merge(tmp_path, env, str(tmp_path / "results/worn"), str(tmp_path / "absent"))
    assert missing.returncode == 2 and "Not a result directory" in missing.stderr


def test_a_stated_reason_reaches_both_merge_steps(tmp_path: Path) -> None:
    env = _workspace(tmp_path) | {"SCAN_OVERRIDE_EDITION": "errata page only"}
    results = [str(tmp_path / "results" / name) for name in ("worn", "clean")]
    result = _merge(tmp_path, env, *results)

    assert result.returncode == 0, result.stderr
    calls = [line for line in result.stdout.splitlines() if line.startswith("inputs: ")]
    assert len(calls) == 2
    assert all("--override-edition errata page only --out" in call for call in calls)


def test_agent_recheck_republishes_only_after_valid_import(tmp_path: Path) -> None:
    env = _workspace(tmp_path)
    merged = tmp_path / "merged"
    run = merged / "runs" / "run"
    run.mkdir(parents=True)
    (run / "config.json").touch()
    (merged / "merge-plan.json").touch()
    edits = tmp_path / "edits.json"
    edits.touch()
    _executable(
        tmp_path / ".venv/bin/book-ocr",
        'test "$1 $2" = "review-queue agent-edits"\necho imported\ntest "$FAIL" = 0',
    )
    for fail in ("1", "0"):
        result = subprocess.run(
            ["bash", "scripts/multi-scan/agent-recheck.sh", str(merged), str(edits)],
            cwd=tmp_path,
            env=env | {"FAIL": fail},
            capture_output=True,
            text=True,
            timeout=20,
        )
        if fail == "1":
            assert result.returncode != 0 and "BOOK_RESUME" not in result.stdout
        else:
            assert result.returncode == 0, result.stderr
            assert (
                result.stdout.index("imported")
                < result.stdout.index("BOOK_RESUME")
                < result.stdout.index("book-ocr-validate-package")
            )
