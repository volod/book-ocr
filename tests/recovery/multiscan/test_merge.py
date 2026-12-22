"""The merged run holds each planted page once, in printed order, from its winner, with reuse."""

import json
from pathlib import Path

import pytest

from book_ocr.contracts.keys import part_identity
from book_ocr.recovery.identity.identify import identify_run
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.multiscan.approval.checks import identity_check
from book_ocr.recovery.multiscan.compose import merged_pdf_path
from book_ocr.recovery.multiscan.constants import MERGED_RUNS_DIRNAME
from book_ocr.recovery.multiscan.merge import (
    MergeOutcome,
    MergeRefusedError,
    merge_results,
    reuse_counts,
)
from book_ocr.recovery.multiscan.plan import plan_path
from book_ocr.recovery.multiscan.profile import profile_scan
from book_ocr.recovery.pipeline.cache import read_record
from book_ocr.recovery.pipeline.constants import PAGES_DIRNAME
from book_ocr.recovery.preprocess.images import read_grey
from book_ocr.recovery.publication.projection.build import project_corpus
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


def test_source_reading_hybrid_recognition_counts_as_recomputed(
    merged: tuple[MergeOutcome, Path], tmp_path: Path
) -> None:
    outcome, _ = merged
    assert outcome.run_dir is not None
    record = read_record(outcome.run_dir / PAGES_DIRNAME / "p0001/layout")
    assert record is not None
    hybrid = record.model_copy(update={"stage": "hybrid", "reused_from": None})
    stage = tmp_path / PAGES_DIRNAME / "p0001/hybrid"
    stage.mkdir(parents=True)
    (stage / "stage.json").write_text(hybrid.model_dump_json(), encoding="ascii")

    assert reuse_counts(tmp_path) == (0, 1)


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


def test_the_merged_result_carries_the_worn_citation_and_names_both_inputs(
    merged: tuple[MergeOutcome, Path], worn_and_clean: tuple[Path, Path]
) -> None:
    outcome, _ = merged
    assert outcome.run_dir is not None
    inputs = [read_identity(run) for run in worn_and_clean]
    assert all(record is not None for record in inputs)
    assert [item.citation for item in outcome.plan.inputs] == [r.citation for r in inputs if r]
    assert [row.relation for row in outcome.plan.relations] == ["same-edition"]
    assert outcome.plan.override_reason == ""

    merged_identity = identify_run(outcome.run_dir).identity
    worn = inputs[0]
    assert worn is not None and merged_identity.citation == worn.citation
    assert merged_identity.scan.merged and merged_identity.source_sha256 == (
        outcome.plan.merged_sha256
    )
    assert [(row.citation, row.source_sha256) for row in merged_identity.derived_from] == [
        (item.citation, item.source_sha256) for item in outcome.plan.inputs
    ]


def test_the_merged_documents_are_new_parts_keyed_by_the_merged_scan(
    merged: tuple[MergeOutcome, Path], worn_and_clean: tuple[Path, Path], tmp_path: Path
) -> None:
    outcome, _ = merged
    assert outcome.run_dir is not None
    runs = {"merged": outcome.run_dir, "worn": worn_and_clean[0], "clean": worn_and_clean[1]}
    records = {
        name: project_corpus(run, tmp_path / name, "local-only", language="en").history.record
        for name, run in runs.items()
    }
    record = records["merged"]
    assert record.source_sha256 == outcome.plan.merged_sha256
    for part in record.parts:
        assert part.document == (
            part_identity(
                outcome.plan.merged_sha256,
                part.segmentation_sha256,
                part.node_id,
                part.part_index,
            ).text
        )
    # Continuity of an edition across scans is the plan's to state, never a key's.
    parts = {name: {part.document for part in row.parts} for name, row in records.items()}
    assert not parts["merged"] & (parts["worn"] | parts["clean"])
    assert record.continuity == [] and all(row.previous is None for row in record.publications)
    assert {item.source_sha256 for item in outcome.plan.inputs} == {
        records["worn"].source_sha256,
        records["clean"].source_sha256,
    }


def test_an_ordinary_run_names_no_inputs(worn_and_clean: tuple[Path, Path]) -> None:
    identity = identify_run(worn_and_clean[0]).identity
    assert not identity.scan.merged and identity.derived_from == []


def test_another_edition_is_refused_unless_the_operator_states_why(
    worn_and_clean: tuple[Path, Path], second_edition: Path, tmp_path: Path
) -> None:
    worn, _ = worn_and_clean
    out = tmp_path / "out"
    with pytest.raises(MergeRefusedError, match="worn and second: other-edition") as refused:
        merge_results([worn, second_edition], out, labels=["worn", "second"], dry_run=True)
    assert "--override-edition" in str(refused.value)
    assert (out / "scan-comparison.md").is_file() and not plan_path(out).exists()

    reason = "the second edition only adds an errata page"
    outcome = merge_results(
        [worn, second_edition], out, labels=["worn", "second"], dry_run=True, override_reason=reason
    )
    assert outcome.plan.override_reason == reason
    assert [row.relation for row in outcome.plan.relations] == ["other-edition"]
    with pytest.raises(ValueError, match="only with a stated reason"):
        type(outcome.plan).model_validate(outcome.plan.model_dump() | {"override_reason": " "})


def test_the_approval_shows_the_merged_identity_and_any_override(
    merged: tuple[MergeOutcome, Path],
) -> None:
    outcome, _ = merged
    assert outcome.run_dir is not None
    identity = identify_run(outcome.run_dir).identity

    check_id, _, status, detail = identity_check(identity, outcome.plan)
    assert (check_id, status) == ("identity", "pass")
    assert detail.startswith(f"{identity.citation} (level isbn); derived from: ")
    assert all(item.citation in detail for item in outcome.plan.inputs)

    overridden = outcome.plan.model_copy(update={"override_reason": "errata page only"})
    _, _, status, detail = identity_check(identity, overridden)
    assert status == "warn" and detail.endswith("were merged because: errata page only")
