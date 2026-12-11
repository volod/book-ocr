"""The merged run holds each planted page once, in printed order, from its winner, with reuse."""

import json
from pathlib import Path

import pytest

from book_ocr.recovery.multiscan.compose import merged_pdf_path
from book_ocr.recovery.multiscan.constants import MERGED_RUNS_DIRNAME
from book_ocr.recovery.multiscan.merge import MergeOutcome, merge_results, plan_path
from book_ocr.recovery.multiscan.profile import profile_scan
from book_ocr.recovery.pipeline.constants import PAGES_DIRNAME
from book_ocr.recovery.preprocess.images import read_grey
from book_ocr.recovery.stages.render import PAGE_IMAGE_FILENAME, RENDER_STAGE
from book_ocr.testing.multiscan import CLEAN, EDITION, WORN, decode, multiscan_registry, page_text

# The scan each edition page is copied from: the worn scan keeps the cover and p. 9.
PLANTED_SOURCE = {page: CLEAN for page in EDITION} | {"cover": WORN, "9": WORN}


@pytest.fixture(scope="module")
def merged(
    worn_and_clean: tuple[Path, Path], tmp_path_factory: pytest.TempPathFactory
) -> tuple[MergeOutcome, Path]:
    out = tmp_path_factory.mktemp("merged") / "out"
    return merge_results(list(worn_and_clean), out, registry=multiscan_registry()), out


def test_each_planted_page_is_copied_once_in_order_from_its_winner(
    merged: tuple[MergeOutcome, Path],
) -> None:
    outcome, _ = merged
    assert outcome.run_dir is not None
    shown = []
    for page in range(1, len(EDITION) + 1):
        image = (
            outcome.run_dir / PAGES_DIRNAME / f"p{page:04d}" / RENDER_STAGE / PAGE_IMAGE_FILENAME
        )
        scan, edition_page, _ = decode(read_grey(image))
        shown.append((edition_page, scan))
    assert shown == [(page, PLANTED_SOURCE[page]) for page in EDITION]
    assert [item.printed for item in outcome.plan.pages] == [None, None, *map(str, range(1, 11))]


def test_recognition_is_reused_from_the_input_that_read_each_page(
    merged: tuple[MergeOutcome, Path], worn_and_clean: tuple[Path, Path]
) -> None:
    outcome, _ = merged
    assert outcome.run_dir is not None
    assert (outcome.plan.reused_stages, outcome.plan.recomputed_stages) == (len(EDITION), 0)
    inputs = {WORN: str(worn_and_clean[0].resolve()), CLEAN: str(worn_and_clean[1].resolve())}
    for number, page in enumerate(EDITION, start=1):
        record = outcome.run_dir / PAGES_DIRNAME / f"p{number:04d}" / "layout" / "stage.json"
        assert json.loads(record.read_text())["reused_from"] == inputs[PLANTED_SOURCE[page]]


def test_the_merged_run_recovers_the_planted_text_and_printed_pages(
    merged: tuple[MergeOutcome, Path],
) -> None:
    outcome, _ = merged
    assert outcome.run_dir is not None
    profile = profile_scan(outcome.run_dir, "merged")

    for page, edition_page in zip(profile.pages, EDITION, strict=True):
        assert page_text(edition_page) in page.text
        assert page.uncertain == 0 and page.copy_of is None
    numbered = [page.printed for page in profile.pages if page.observed]
    assert numbered == [str(n) for n in range(1, 11)]


def test_a_rerun_resumes_the_same_merge(
    merged: tuple[MergeOutcome, Path], worn_and_clean: tuple[Path, Path]
) -> None:
    outcome, out = merged
    again = merge_results(list(worn_and_clean), out, registry=multiscan_registry())

    assert again.run_dir == outcome.run_dir
    assert len(list((out / MERGED_RUNS_DIRNAME).iterdir())) == 1
    assert again.plan == outcome.plan


def test_a_merge_of_other_inputs_into_the_same_directory_is_refused(
    merged: tuple[MergeOutcome, Path], worn_and_clean: tuple[Path, Path]
) -> None:
    _, out = merged
    worn, clean = worn_and_clean
    with pytest.raises(ValueError, match="merge of other inputs"):
        merge_results([clean, worn], out, registry=multiscan_registry())


def test_a_dry_run_writes_the_plan_and_pdf_and_recognizes_nothing(
    worn_and_clean: tuple[Path, Path], tmp_path: Path
) -> None:
    outcome = merge_results(list(worn_and_clean), tmp_path / "out", dry_run=True)

    assert outcome.run_dir is None and outcome.plan.run_dir is None
    assert plan_path(tmp_path / "out").is_file() and merged_pdf_path(tmp_path / "out").is_file()
    assert (tmp_path / "out" / "scan-comparison.md").is_file()
    assert not (tmp_path / "out" / MERGED_RUNS_DIRNAME).exists()


def test_a_changed_merged_pdf_is_refused(worn_and_clean: tuple[Path, Path], tmp_path: Path) -> None:
    out = tmp_path / "out"
    merge_results(list(worn_and_clean), out, dry_run=True)
    merged_pdf_path(out).write_bytes(b"%PDF-1.4 changed")

    with pytest.raises(ValueError, match="changed since the merge plan"):
        merge_results(list(worn_and_clean), out, registry=multiscan_registry())
