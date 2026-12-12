"""Where a merge keeps its plan, and reading and writing it.

The plan sits at `<out>/merge-plan.json`, beside the merged run under `<out>/runs/<run>`, so a
merged run finds the plan that names its inputs. Identification reads it to name a merged
result's inputs; the merge and the approval read and write it here too.
"""

from pathlib import Path

from book_ocr.contracts.multiscan import MergePlan
from book_ocr.recovery.multiscan.constants import MERGE_PLAN_JSON
from book_ocr.support.fsutil import atomic_write_text


def plan_path(out_dir: Path) -> Path:
    return out_dir / MERGE_PLAN_JSON


def read_plan(path: Path) -> MergePlan:
    return MergePlan.model_validate_json(path.read_text(encoding="utf-8"))


def write_plan(path: Path, plan: MergePlan) -> None:
    atomic_write_text(path, plan.model_dump_json(indent=2) + "\n")


def merge_plan_of(run_dir: Path) -> Path | None:
    """The merge plan of a merged run: `<out>/merge-plan.json` above `<out>/runs/<run>`."""
    candidate = plan_path(run_dir.parent.parent)
    return candidate if candidate.is_file() else None


def merged_plan(run_dir: Path, source_sha256: str) -> MergePlan | None:
    """The plan of the merge that composed this run's source, or None for an ordinary run."""
    path = merge_plan_of(run_dir)
    if path is None:
        return None
    plan = read_plan(path)
    return plan if plan.merged_sha256 == source_sha256 else None
