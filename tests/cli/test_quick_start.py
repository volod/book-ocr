"""Exercise the quick-start entry point without installing engines or needing a GPU."""

import os
import pty
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.io import queue_path
from book_ocr.testing.review_run import body, write_run


def _executable(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/bash\nset -euo pipefail\n{body}\n", encoding="ascii")
    path.chmod(0o755)


_MAKE_STATE = frozenset({"MAKELEVEL", "MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES"})
_FAKE_BOOK_OCR = """if [[ "$1 $2" = 'review-queue open' ]]; then
  exit 0
fi
test "$1" = run
test "$2" = "$PWD/scan.pdf"
test "$3" = --config
test "$4" = samples/aerospace-engineering/mineru-standard-cuda.yaml
if [[ "$5" = --dry-run ]]; then
  echo preflight
else
  test "$5" = --out-dir
  mkdir "$6/generated-run"
  touch "$6/generated-run/config.json"
  echo recognition
fi"""
_FAKE_MAKE = """printf '%s\n' "$*"
if [[ "$1" = doctor-cuda && "$FAIL_PROBE" = 1 ]]; then exit 8; fi
if [[ "$1" = book-ocr-render && "$FAIL_RENDER" = 1 ]]; then
  exit 7
fi
if [[ "$1" = book-ocr-review-queue ]]; then
  run_dir="${2#BOOK_RUN=}"
  mkdir -p "$run_dir/review"
  cp "$FIXTURE_QUEUE" "$run_dir/review/queue.json"
fi
if [[ "$1" = book-ocr-identify ]]; then
  run_dir="${2#BOOK_RUN=}"
  mkdir -p "$run_dir/metadata"
  printf '{"citation": "Example, A. (2019). Planted.", "folder_name": "planted-example-2019"}' \
    > "$run_dir/metadata/document_identity.json"
fi"""


def _workspace(tmp_path: Path, empty_queue: bool, fail_render: bool) -> dict[str, str]:
    """Copy the entry point into a fake project and return the environment that drives it."""
    repo = Path(__file__).resolve().parents[2]
    for relative in (
        "scripts/quick-start/qs.sh",
        "scripts/quick-start/finish.sh",
        "scripts/shared/common.sh",
        "make/config.mk",
        "make/recovery.mk",
    ):
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / relative, destination)
    (tmp_path / "Makefile").write_text(
        "PROJECT_ROOT := $(CURDIR)\ninclude make/config.mk\ninclude make/recovery.mk\n",
        encoding="ascii",
    )
    (tmp_path / "scan.pdf").touch()
    data = tmp_path / "data"
    fake_bin = tmp_path / "bin"
    confidence = None if empty_queue else 0.5
    fixture_run = write_run(tmp_path, body("Synthetic text", confidence=confidence), image=False)
    build_review_queue(fixture_run)
    _executable(fake_bin / "nvidia-smi", "echo GPU")
    _executable(
        data / "venvs/book-mineru-cuda/bin/mineru-models-download",
        'test "$MINERU_HOME" = "$DATA_DIR/cache/book-survey/mineru"\necho models',
    )
    _executable(tmp_path / ".venv/bin/python", f'exec {shlex.quote(sys.executable)} "$@"')
    _executable(tmp_path / ".venv/bin/book-ocr", _FAKE_BOOK_OCR)
    _executable(fake_bin / "make", _FAKE_MAKE)
    # An outer make (as in `make ci`) would otherwise make the inner one print its directory.
    inherited = {key: value for key, value in os.environ.items() if key not in _MAKE_STATE}
    return inherited | {
        "PATH": f"{fake_bin}:{os.environ['PATH']}",
        "PROJECT_ROOT": str(tmp_path),
        "DATA_DIR": str(data),
        "FAIL_PROBE": "0",
        "FAIL_RENDER": str(int(fail_render)),
        "FIXTURE_QUEUE": str(queue_path(fixture_run)),
        "BOOK_LANGUAGE": "fr",
    }


def _run(
    tmp_path: Path, env: dict[str, str], interactive: bool
) -> subprocess.CompletedProcess[str]:
    make = shutil.which("make")
    assert make is not None
    stdin = subprocess.DEVNULL
    if interactive:
        master, stdin = pty.openpty()
        os.write(master, b"\n")
    try:
        return subprocess.run(
            [make, "quick-start", str(tmp_path / "scan.pdf")],
            cwd=tmp_path,
            env=env,
            stdin=stdin,
            capture_output=True,
            text=True,
            timeout=10,
        )
    finally:
        if interactive:
            os.close(stdin)
            os.close(master)


def _assert_finished(output: str, log: Path) -> None:
    run_dir = log.parent / "generated-run"
    assert output.index("book-ocr-validate ") < output.index("book-ocr-project ")
    assert output.index("book-ocr-package ") < output.index("book-ocr-validate-package ")
    assert "BOOK_LICENCE=local-only BOOK_LANGUAGE=fr" in output
    # The book is identified before the vault, which is named from its citation.
    assert output.index("book-ocr-identify ") < output.index("book-ocr-render ")
    assert "BOOK_OUTPUT=" not in output
    vault = run_dir / "vault" / "planted-example-2019"
    assert f"BOOK_DIR={vault}" in output
    assert "Finished. Citation: Example, A. (2019). Planted.\n" in output
    summary = output.split("Local artifacts", 1)[1]
    for path in (vault, run_dir / "corpus", log.parent / "knowledge.zip", log):
        assert str(path) in summary
    # The packager refuses a target inside the run, so the package sits beside it.
    assert f"BOOK_PACKAGE={log.parent / 'knowledge.zip'}" in output


@pytest.mark.parametrize(
    ("interactive", "empty_queue", "fail_render"),
    [
        (False, False, False),
        (False, False, True),
        (False, True, False),
        (True, False, False),
        (True, True, False),
    ],
)
def test_quick_start_runs_in_order_and_preserves_the_log(
    tmp_path: Path, interactive: bool, empty_queue: bool, fail_render: bool
) -> None:
    env = _workspace(tmp_path, empty_queue, fail_render)
    result = _run(tmp_path, env, interactive)

    (log,) = (tmp_path / "data").glob("book-ocr/quick-start.*/quick-start.log")
    output = log.read_text(encoding="ascii")
    assert output == result.stdout
    assert (
        output.index("BOOK_SURVEY_ENVS=mineru-cuda")
        < output.index("doctor-cuda")
        < output.index("models")
    )
    assert output.index("bootstrap\n") < output.index("preflight\n") < output.index("recognition\n")
    assert output.index("book-ocr-structure ") < output.index("book-ocr-review-queue ")
    assert ("Review deferred" in output) == (not interactive and not empty_queue)
    assert ("Press Enter here" in output) == (interactive and not empty_queue)
    assert ("No review entries" in output) == empty_queue
    if fail_render:
        assert result.returncode == 2
        assert "Failed during 4/5" in output
        assert "book-ocr-project " not in output
        assert "Finished." not in output
    else:
        assert result.returncode == 0, result.stderr
        _assert_finished(output, log)


def test_missing_cuda_dependency_stops_before_weights(tmp_path: Path) -> None:
    env = _workspace(tmp_path, empty_queue=True, fail_render=False)
    result = _run(tmp_path, env | {"FAIL_PROBE": "1"}, interactive=False)
    assert result.returncode != 0
    assert "doctor-cuda" in result.stdout
    assert "models" not in result.stdout
    assert "recognition" not in result.stdout


def test_a_rerun_continues_the_published_histories(tmp_path: Path) -> None:
    """The shared finishing steps name an earlier corpus history and package, and only then."""
    env = _workspace(tmp_path, empty_queue=True, fail_render=False)
    work, corpus = tmp_path / "work", tmp_path / "work" / "run" / "corpus"
    corpus.parent.mkdir(parents=True)
    script = (
        "set -Eeuo pipefail; trap 'echo TRAPPED' ERR; source scripts/quick-start/finish.sh; "
        "flow=test cli=false worksheet_pid= book_language=en workflow_log=log; "
        'bocr_finish_run "$1/run" "$1"'
    )

    def finish() -> str:
        command = ["bash", "-c", script, "bash", str(work)]
        done = subprocess.run(
            command, cwd=tmp_path, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True
        )
        assert done.returncode == 0, done.stderr
        return done.stdout

    first = finish()
    assert first.count("BOOK_HISTORY=\n") == 2 and "TRAPPED" not in first
    history = corpus / f"publication-history-{'a' * 64}.json"
    corpus.mkdir()
    history.touch()
    (work / "knowledge.zip").touch()
    again = finish()
    assert (
        f"BOOK_CORPUS={corpus} BOOK_LICENCE=local-only BOOK_LANGUAGE=en BOOK_HISTORY={history}\n"
        in again
    )
    assert f"BOOK_LANGUAGE=en BOOK_HISTORY={work / 'knowledge.zip'}\n" in again
