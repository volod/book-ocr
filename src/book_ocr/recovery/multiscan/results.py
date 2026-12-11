"""Find the recovery run inside an operator's result directory, and its package.

A result is a run directory, a quick-start work directory holding one run, or a merge output
directory holding one run under `runs/`. The package sits beside the run, never inside it.
"""

from pathlib import Path

from book_ocr.recovery.multiscan.constants import MERGED_RUNS_DIRNAME, PACKAGE_FILENAME
from book_ocr.recovery.pipeline.constants import CONFIG_FILENAME


def resolve_run(result: Path) -> Path:
    """The one run a result names; refuse a directory that holds none or several."""
    if (result / CONFIG_FILENAME).is_file():
        return result
    for pattern in (f"*/{CONFIG_FILENAME}", f"{MERGED_RUNS_DIRNAME}/*/{CONFIG_FILENAME}"):
        runs = sorted(path.parent for path in result.glob(pattern))
        if len(runs) == 1:
            return runs[0]
        if len(runs) > 1:
            names = ", ".join(run.name for run in runs)
            raise ValueError(f"{result} holds several runs ({names}); name one of them")
    raise ValueError(f"{result} is not a book-ocr result: no run with {CONFIG_FILENAME} found")


def package_of(run_dir: Path) -> Path | None:
    """The knowledge package published beside a run, when there is one."""
    for folder in (run_dir.parent, run_dir.parent.parent):
        candidate = folder / PACKAGE_FILENAME
        if candidate.is_file():
            return candidate
    return None


def unique_labels(names: list[str]) -> list[str]:
    """The names, with a counter on any that repeats so every label is distinct."""
    seen: dict[str, int] = {}
    labels = []
    for name in names:
        seen[name] = seen.get(name, 0) + 1
        labels.append(name if names.count(name) == 1 else f"{name}#{seen[name]}")
    return labels
