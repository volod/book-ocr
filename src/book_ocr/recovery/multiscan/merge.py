"""Merge two or more recovered scans: compare, compose the merged PDF, and recover it.

The merge refuses inputs whose identity records say they are not one edition (`other-edition`
or `conflict`) unless the operator states why they are merged anyway; the comparison is written
first, so the report shows why. The merged PDF runs under the first input's stage profile with every input run offered for
reuse, so a page whose image is unchanged takes its committed readings and only the stages that
read the source repeat. The run directory is recorded in the plan before recognition starts, so
a stopped merge resumes from the same output directory. The finished run gets its structure and
review queue like any run; publication is the ordinary render, project, and package steps.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from book_ocr.contracts.multiscan import MergePlan, ScanComparison, ScanRelation
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.multiscan.compare import compare_results
from book_ocr.recovery.multiscan.compose import compose_merge, merged_pdf_path
from book_ocr.recovery.multiscan.constants import MERGED_RUNS_DIRNAME
from book_ocr.recovery.multiscan.plan import plan_path, read_plan, write_plan
from book_ocr.recovery.multiscan.relations import refused
from book_ocr.recovery.multiscan.report import write_comparison
from book_ocr.recovery.multiscan.results import resolve_run
from book_ocr.recovery.pipeline.cache import read_record
from book_ocr.recovery.pipeline.config import RunRequest, read_config
from book_ocr.recovery.pipeline.constants import CONFIG_FILENAME, PAGES_DIRNAME
from book_ocr.recovery.pipeline.runner import new_run_dir, resume_run, start_run
from book_ocr.recovery.recognition.hybrid import HYBRID_STAGE
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.recognize import RECOGNITION_STAGES
from book_ocr.support.fsutil import sha256_file


class MergeRefusedError(ValueError):
    """The inputs are not one edition and no reason to merge them anyway was given."""


@dataclass(frozen=True, slots=True)
class MergeOutcome:
    plan: MergePlan
    plan_path: Path
    run_dir: Path | None


def merge_results(
    results: Sequence[Path],
    out_dir: Path,
    *,
    labels: Sequence[str] = (),
    dry_run: bool = False,
    registry: StageRegistry | None = None,
    override_reason: str = "",
) -> MergeOutcome:
    """Plan the merge (or reuse the plan already in `out_dir`), then recover the merged PDF.

    ``override_reason`` lets inputs that are not one edition be merged, and is recorded.
    """
    path = plan_path(out_dir)
    if path.is_file():
        plan = read_plan(path)
        _same_inputs(plan, results)
        _same_merged_pdf(plan, out_dir)
    else:
        compared = compare_results(results, labels)
        write_comparison(compared.record, out_dir)
        blocked = refused(compared.record.relations)
        if blocked and not override_reason.strip():
            raise MergeRefusedError(_refusal(compared.record, blocked))
        plan = compose_merge(compared, out_dir, override_reason.strip() if blocked else "")
        write_plan(path, plan)
    if dry_run:
        return MergeOutcome(plan, path, None)
    run_dir = _recover(plan, path, out_dir, registry)
    build_structure(run_dir)
    build_review_queue(run_dir)
    reused, recomputed = reuse_counts(run_dir)
    update = {"run_dir": str(run_dir), "reused_stages": reused, "recomputed_stages": recomputed}
    plan = plan.model_copy(update=update)
    write_plan(path, plan)
    return MergeOutcome(plan, path, run_dir)


def _recover(plan: MergePlan, path: Path, out_dir: Path, registry: StageRegistry | None) -> Path:
    if plan.run_dir is not None and (Path(plan.run_dir) / CONFIG_FILENAME).is_file():
        return resume_run(Path(plan.run_dir), registry=registry).run_dir
    if plan.run_dir is not None and Path(plan.run_dir).exists():
        raise ValueError(
            f"{plan.run_dir} was started and holds no run configuration; remove it to restart"
        )
    inputs = [Path(item.run_dir) for item in plan.inputs]
    first = read_config(inputs[0])
    if plan.run_dir is None:
        run_id, run_dir = new_run_dir(out_dir.resolve() / MERGED_RUNS_DIRNAME)
        write_plan(path, plan.model_copy(update={"run_dir": str(run_dir)}))
    else:
        run_dir = Path(plan.run_dir)
        run_id = run_dir.name.rsplit("-", 1)[-1]
    request = RunRequest(
        source=merged_pdf_path(out_dir),
        pages="1-",
        batch_pages=first.batch_pages,
        max_attempts=first.max_attempts,
        stages=tuple(first.stages),
        reuse_from=inputs[0],
        reuse_also=tuple(inputs[1:]),
        recognition_cross_check=first.recognition_cross_check,
    )
    run_dir.parent.mkdir(parents=True, exist_ok=True)
    return start_run(request, run_dir.parent, registry, run_dir=run_dir, run_id=run_id).run_dir


def reuse_counts(run_dir: Path) -> tuple[int, int]:
    """Recognition stages copied from an input run, and those that ran again."""
    reused = recomputed = 0
    for stage in (*RECOGNITION_STAGES, HYBRID_STAGE):
        for record_dir in sorted((run_dir / PAGES_DIRNAME).glob(f"*/{stage}")):
            record = read_record(record_dir)
            if record is None:
                continue
            if record.reused_from is not None:
                reused += 1
            else:
                recomputed += 1
    return reused, recomputed


def _refusal(record: ScanComparison, blocked: list[ScanRelation]) -> str:
    pairs = "; ".join(
        f"{record.scans[row.scan].label} and {record.scans[row.other_scan].label}: "
        f"{row.relation} ({row.reason})"
        for row in blocked
    )
    return (
        f"the inputs are not one edition ({pairs}); merge them only with a stated reason "
        "(book-ocr scan-merge --override-edition REASON, make merge-scan SCAN_OVERRIDE_EDITION=)"
    )


def _same_inputs(plan: MergePlan, results: Sequence[Path]) -> None:
    if not results:
        return
    given = [str(resolve_run(result).resolve()) for result in results]
    planned = [item.run_dir for item in plan.inputs]
    if given != planned:
        raise ValueError(
            "the output directory already holds a merge of other inputs; "
            "name the same inputs in the same order, or choose another output directory"
        )


def _same_merged_pdf(plan: MergePlan, out_dir: Path) -> None:
    merged = merged_pdf_path(out_dir)
    if not merged.is_file() or sha256_file(merged) != plan.merged_sha256:
        raise ValueError(f"{merged} is missing or changed since the merge plan was written")
