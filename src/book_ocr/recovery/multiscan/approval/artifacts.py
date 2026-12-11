"""The files an approval judges, their digests, and where the approval writes.

An approval holds the digest of each artifact present when it was decided. Any later change to
one of them, or a new or vanished artifact, leaves the approval stale.
"""

from pathlib import Path
from typing import Final

from book_ocr.contracts.multiscan import ApprovalVerdicts, ScanApproval
from book_ocr.recovery.document.structure.io import structure_path
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.multiscan.constants import MERGE_PLAN_JSON
from book_ocr.recovery.multiscan.results import package_of
from book_ocr.recovery.pipeline.constants import CONFIG_FILENAME, METADATA_DIRNAME
from book_ocr.recovery.publication.validate.constants import VALIDATION_FILENAME
from book_ocr.recovery.review.io import manifest_path, queue_path
from book_ocr.support.fsutil import atomic_write_text, sha256_file

APPROVAL_DIRNAME: Final = "approval"
APPROVAL_JSON: Final = "approval.json"
APPROVAL_MARKDOWN: Final = "approval.md"
PROMPT_FILENAME: Final = "prompt.md"
AGENT_VERDICTS_JSON: Final = "agent-verdicts.json"
SAMPLE_DIRNAME: Final = "sample"
VAULT_DIRNAME: Final = "vault"
DECISIONS_FILENAME: Final = "decisions.json"


def approval_dir(run_dir: Path) -> Path:
    return run_dir / APPROVAL_DIRNAME


def validation_path(run_dir: Path) -> Path:
    """The validation record of the run's vault, where it exists, else where it would be.

    Render writes the vault to `vault/<citation folder>/` by default; an earlier quick-start
    wrote it to `vault/` itself. Any other vault under `vault/` is found too.
    """
    root = run_dir / VAULT_DIRNAME
    record = Path(METADATA_DIRNAME) / VALIDATION_FILENAME
    identity = read_identity(run_dir)
    candidates = [root / identity.folder_name / record] if identity is not None else []
    candidates.append(root / record)
    candidates.extend(sorted(root.glob(f"*/{record.as_posix()}")))
    return next((path for path in candidates if path.is_file()), candidates[0])


def merge_plan_of(run_dir: Path) -> Path | None:
    """The merge plan of a merged run: `<out>/merge-plan.json` above `<out>/runs/<run>`."""
    candidate = run_dir.parent.parent / MERGE_PLAN_JSON
    return candidate if candidate.is_file() else None


def artifact_paths(run_dir: Path) -> dict[str, Path]:
    """Every artifact an approval binds to, by name, when present."""
    found = {
        "config": run_dir / CONFIG_FILENAME,
        "structure": structure_path(run_dir),
        "quality-manifest": manifest_path(run_dir),
        "review-queue": queue_path(run_dir),
        "reviewer-decisions": queue_path(run_dir).parent / DECISIONS_FILENAME,
        "vault-validation": validation_path(run_dir),
    }
    package = package_of(run_dir)
    if package is not None:
        found["package"] = package
    plan = merge_plan_of(run_dir)
    if plan is not None:
        found["merge-plan"] = plan
    return {name: path for name, path in found.items() if path.is_file()}


def artifact_digests(run_dir: Path) -> dict[str, str]:
    return {name: sha256_file(path) for name, path in sorted(artifact_paths(run_dir).items())}


def stale_artifacts(run_dir: Path, approval: ScanApproval) -> list[str]:
    """Names of the artifacts that changed, appeared, or vanished since the approval."""
    now = artifact_digests(run_dir)
    names = sorted(set(now) | set(approval.artifacts))
    return [name for name in names if now.get(name) != approval.artifacts.get(name)]


def read_approval(run_dir: Path) -> ScanApproval | None:
    path = approval_dir(run_dir) / APPROVAL_JSON
    if not path.is_file():
        return None
    return ScanApproval.model_validate_json(path.read_text(encoding="utf-8"))


def write_approval(run_dir: Path, approval: ScanApproval, markdown: str) -> Path:
    folder = approval_dir(run_dir)
    folder.mkdir(parents=True, exist_ok=True)
    atomic_write_text(folder / APPROVAL_JSON, approval.model_dump_json(indent=2) + "\n")
    atomic_write_text(folder / APPROVAL_MARKDOWN, markdown)
    return folder / APPROVAL_JSON


def read_agent_verdicts(path: Path) -> ApprovalVerdicts:
    return ApprovalVerdicts.model_validate_json(path.read_text(encoding="utf-8"))
