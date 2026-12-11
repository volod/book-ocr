"""Reuse from several runs: each key comes from the first run that holds it, named on its record."""

import json
from pathlib import Path

import pytest

from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.pipeline.config import RunRequest, preflight, read_config
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.testing.stages import CountingRender, CountingStage, registry_with


def _stages(k: int) -> tuple[BookStageSpec, ...]:
    return (BookStageSpec(name="render"), BookStageSpec(name="counted", params={"k": k}))


def test_each_stage_is_reused_from_the_first_run_holding_its_key(
    scan_pdf: Path, out_root: Path
) -> None:
    counted = CountingStage("counted")
    registry = registry_with(CountingRender(), counted)
    request = RunRequest(source=scan_pdf, pages="1-3", stages=_stages(1))
    first = start_run(request, out_root, registry).run_dir
    other = RunRequest(source=scan_pdf, pages="1-6", stages=_stages(1))
    second = start_run(other, out_root, registry).run_dir
    counted.calls.clear()

    reused = RunRequest(source=scan_pdf, stages=_stages(1), reuse_from=first, reuse_also=(second,))
    third = start_run(reused, out_root, registry)

    assert not counted.calls
    assert third.manifest.summary["counted"]["reused"] == 6
    sources = [
        json.loads((third.run_dir / f"pages/p000{page}/counted/stage.json").read_text())[
            "reused_from"
        ]
        for page in range(1, 7)
    ]
    assert sources == [str(first)] * 3 + [str(second)] * 3
    config = read_config(third.run_dir)
    assert (config.reuse_from, config.reuse_also) == (str(first.resolve()), [str(second.resolve())])


def test_further_runs_need_a_first_and_must_be_runs(scan_pdf: Path, tmp_path: Path) -> None:
    registry = registry_with(CountingRender(), CountingStage("counted"))
    alone = RunRequest(source=scan_pdf, stages=_stages(1), reuse_also=(tmp_path,))
    assert any("reuse_also needs reuse_from" in e for e in preflight(alone, registry).errors)

    bad = RunRequest(
        source=scan_pdf, stages=_stages(1), reuse_from=tmp_path, reuse_also=(tmp_path,)
    )
    errors = preflight(bad, registry).errors
    assert sum("is not a book-ocr run" in error for error in errors) == 2


@pytest.mark.parametrize("field", ["reuse_from", "reuse_also"])
def test_a_run_without_reuse_records_none(scan_pdf: Path, out_root: Path, field: str) -> None:
    registry = registry_with(CountingRender(), CountingStage("counted"))
    run = start_run(RunRequest(source=scan_pdf, stages=_stages(1)), out_root, registry).run_dir
    assert getattr(read_config(run), field) in (None, [])
