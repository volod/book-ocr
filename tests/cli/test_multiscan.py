"""The scan-compare, scan-merge, and scan-approve commands and their Make targets."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.cli.context import set_stage_registry
from book_ocr.testing.multiscan import (
    CLEAN,
    SECOND,
    WORN,
    clean_layout,
    multiscan_registry,
    recover_scan,
    worn_layout,
)

RUNNER = CliRunner()
REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def results(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    root = tmp_path_factory.mktemp("cli-multiscan")
    worn = recover_scan(root, "worn", WORN, worn_layout())
    clean = recover_scan(root, "clean", CLEAN, clean_layout())
    # A quick-start work directory holds one run: the commands accept either.
    return worn.parent.parent, clean


def _mounted() -> typer.Typer:
    mounted = typer.Typer()

    @mounted.callback()
    def supply_registry(ctx: typer.Context) -> None:
        set_stage_registry(ctx, multiscan_registry())

    mounted.add_typer(book_app, name="book")
    return mounted


def test_scan_compare_prints_the_recommendation_and_writes_the_report(
    results: tuple[Path, Path], tmp_path: Path
) -> None:
    out = tmp_path / "report"
    args = ["scan-compare", *map(str, results), "--out", str(out), "--label", "a", "--label", "b"]
    result = RUNNER.invoke(book_app, args)

    assert result.exit_code == 0, result.output
    assert "[book-ocr] a: Example, A. (2019). Spacecraft Handbook" in result.output
    assert "[book-ocr] a / b: same-edition (ISBN 9781234567897 is shared)" in result.output
    assert "[book-ocr] b: 10 PDF pages, 10 edition pages, 0 held twice, lacks 9" in result.output
    assert "recommendation: Merge" in result.output
    assert (out / "scan-comparison.md").is_file() and (out / "scan-comparison.json").is_file()


def test_scan_compare_refuses_one_result(results: tuple[Path, Path]) -> None:
    result = RUNNER.invoke(book_app, ["scan-compare", str(results[0])])
    assert result.exit_code == 2 and "at least two" in result.output


def test_scan_merge_then_approve(results: tuple[Path, Path], tmp_path: Path) -> None:
    out = tmp_path / "merged"
    args = ["book", "scan-merge", "--in", str(results[0]), "--in", str(results[1])]
    dry = RUNNER.invoke(_mounted(), [*args, "--out", str(out), "--dry-run"])
    assert dry.exit_code == 0, dry.output
    assert "merged 12 pages: worn 2, clean 10" in dry.output and "nothing recognized" in dry.output

    merged = RUNNER.invoke(_mounted(), [*args, "--out", str(out)])
    assert merged.exit_code == 0, merged.output
    assert "recognition reused 12, recomputed 0" in merged.output
    identified = RUNNER.invoke(book_app, ["identify", str(out)])
    assert identified.exit_code == 0, identified.output
    assert "  derived from: Example, A. (2019). Spacecraft Handbook" in identified.output
    assert "  derived from: Untitled book (2nd ed.). (2019). Orbit House Press." in (
        identified.output
    )

    answers = "y\n" * 3 + "match\n" * 8 + "none\n" + "tester\n" + "approved\n" + "ok\n"
    approve = RUNNER.invoke(book_app, ["scan-approve", str(out), "--seed", "1"], input=answers)
    assert approve.exit_code == 0, approve.output
    assert "Recorded approved" in approve.output

    status = RUNNER.invoke(book_app, ["scan-approve", str(out), "--status"])
    assert status.exit_code == 0 and "approved by tester" in status.output


def test_scan_merge_refuses_another_edition_without_a_reason(
    results: tuple[Path, Path], tmp_path: Path
) -> None:
    second = recover_scan(tmp_path / "second", "second", SECOND, clean_layout(complete=True))
    args = ["scan-merge", "--in", str(results[0]), "--in", str(second), "--dry-run"]
    refused = RUNNER.invoke(book_app, [*args, "--out", str(tmp_path / "refused")])
    assert refused.exit_code == 2
    assert "not one edition" in refused.output and "--override-edition" in refused.output

    reason = "--override-edition=errata page only"
    allowed = RUNNER.invoke(book_app, [*args, "--out", str(tmp_path / "allowed"), reason])
    assert allowed.exit_code == 0, allowed.output
    assert "merged across editions because: errata page only" in allowed.output


def test_scan_merge_needs_two_inputs(tmp_path: Path) -> None:
    result = RUNNER.invoke(book_app, ["scan-merge", "--in", "a", "--out", str(tmp_path)])
    assert result.exit_code == 2 and "at least two --in" in result.output


def test_scan_approve_status_without_an_approval_exits_one(results: tuple[Path, Path]) -> None:
    result = RUNNER.invoke(book_app, ["scan-approve", str(results[1]), "--status"])
    assert result.exit_code == 1 and "no approval recorded" in result.output


def test_scan_approve_reasks_an_answer_outside_the_choices(
    results: tuple[Path, Path], tmp_path: Path
) -> None:
    run = tmp_path / "clean"
    shutil.copytree(results[1], run, symlinks=True)
    answers = "y\n" * 3 + "maybe\nmatch\n" + "match\n" * 7 + "none\ntester\nneeds-work\n\n"
    result = RUNNER.invoke(book_app, ["scan-approve", str(run)], input=answers)

    assert result.exit_code == 1, result.output
    assert "Answer one of: match, mismatch, skip" in result.output
    assert "Recorded needs-work" in result.output


@pytest.mark.parametrize(
    ("goal", "expected"),
    [
        ("compare-scan", ("args=('/r/one' '/r/two')", 'scan-compare "${args[@]}"')),
        ("approve-scan", ("args=('/r/one' '/r/two')", 'scan-approve "${args[@]}"')),
        ("merge-scan", ('SCAN_OVERRIDE_EDITION=""', "multi-scan/merge.sh\" '/r/one' '/r/two'")),
    ],
)
def test_make_targets_take_result_directories_as_arguments(
    goal: str, expected: tuple[str, ...]
) -> None:
    make = shutil.which("make")
    assert make is not None
    env = {key: value for key, value in os.environ.items() if not key.startswith("MAKE")}
    result = subprocess.run(
        [make, "-n", "-C", str(REPO), goal, "/r/one", "/r/two"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    for fragment in expected:
        assert fragment in result.stdout
