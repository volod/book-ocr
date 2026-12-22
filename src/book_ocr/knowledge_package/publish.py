"""Move a staged package into place without ever replacing something that is not a package.

Each build stages in its own directory beside the target, so two builds never write into one
another. Publication holds the parent directory's lock while it compares the target's history
with the new one and swaps the package in: a build that would drop a published row is refused.
"""

import fcntl
import os
import shutil
import tempfile
import zipfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from book_ocr.contracts.package import MANIFEST_NAME
from book_ocr.knowledge_package.archive import write_zip
from book_ocr.knowledge_package.constants import REPLACED_SUFFIX, STAGING_INFIX, ZIP_SUFFIX
from book_ocr.knowledge_package.history import package_history
from book_ocr.knowledge_package.members import staged_files
from book_ocr.knowledge_package.verify import PackageError, read_package
from book_ocr.recovery.publication.projection.history import HistoryState, require_extension
from book_ocr.support.fsutil import directory_lock

_PACKAGE_DIRNAME = "package"


def refuse_target(out: Path, run_dir: Path) -> None:
    """Refuse a target inside the run, and an existing target that is not a knowledge package."""
    target = out.resolve()
    run = run_dir.resolve()
    if target == run or run in target.parents or target in run.parents:
        raise ValueError(f"refusing to write a package over or inside the run {run_dir}")
    if not (out.exists() or out.is_symlink()):
        return
    if out.is_symlink():
        raise ValueError(f"{out} is a link; choose a new package path")
    if out.name.endswith(ZIP_SUFFIX):
        if not (out.is_file() and zipfile.is_zipfile(out) and _zip_has_manifest(out)):
            raise ValueError(f"{out} exists and is not a knowledge package ZIP")
    elif not out.is_dir() or (any(out.iterdir()) and not (out / MANIFEST_NAME).is_file()):
        raise ValueError(f"{out} exists and is not a knowledge package directory")


@contextmanager
def staging_directory(out: Path) -> Iterator[Path]:
    """A new directory only this build writes, removed afterwards whatever happens.

    The build holds its staging directory's lock. A killed build's lock is free, so the next
    build of the same target removes what it left, and never a running build's directory.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    prefix = f".{out.name}{STAGING_INFIX}"
    with directory_lock(out.parent):
        for leftover in sorted(out.parent.glob(f"{prefix}*")):
            _discard_abandoned(leftover)
        staging = Path(tempfile.mkdtemp(prefix=prefix, dir=out.parent))
        held = os.open(staging, os.O_RDONLY | os.O_DIRECTORY)
        fcntl.flock(held, fcntl.LOCK_EX)
    try:
        package = staging / _PACKAGE_DIRNAME
        package.mkdir()
        yield package
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        os.close(held)


def published_package_history(out: Path) -> HistoryState | None:
    """The history of the package ``out`` holds now; a package this release cannot verify stays."""
    if not out.exists() or (out.is_dir() and not any(out.iterdir())):
        return None
    try:
        package = read_package(out)
    except PackageError as exc:
        raise ValueError(
            f"{out} is kept: its publication history cannot be verified, so it is not replaced; "
            f"choose a new package path ({exc})"
        ) from exc
    return package_history(package.files, package.manifest.source.sha256)


def publish(package: Path, files: Mapping[str, bytes], out: Path, history: HistoryState) -> bool:
    """Swap the staged package in for ``out`` when it extends it; report whether nothing changed."""
    with directory_lock(out.parent):
        restore_replaced(out)
        require_extension(published_package_history(out), history, out)
        if out.name.endswith(ZIP_SUFFIX):
            return _publish_zip(files, package.with_name(out.name), out)
        return _publish_directory(package, out)


def restore_replaced(out: Path) -> None:
    """Put back a directory target a killed swap had moved aside, or drop its finished leftover."""
    replaced = out.with_name(out.name + REPLACED_SUFFIX)
    if not (replaced / MANIFEST_NAME).is_file():
        return
    if out.exists():
        shutil.rmtree(replaced)
    else:
        os.replace(replaced, out)


def _publish_zip(files: Mapping[str, bytes], partial: Path, out: Path) -> bool:
    write_zip(files, partial)
    if out.is_file() and out.read_bytes() == partial.read_bytes():
        return True
    os.replace(partial, out)
    return False


def _publish_directory(package: Path, out: Path) -> bool:
    if out.is_dir() and staged_files(out) == staged_files(package):
        return True
    if not out.exists():
        os.replace(package, out)
        return False
    replaced = out.with_name(out.name + REPLACED_SUFFIX)
    os.replace(out, replaced)
    os.replace(package, out)
    shutil.rmtree(replaced)
    return False


def _discard_abandoned(staging: Path) -> None:
    try:
        held = os.open(staging, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return
    try:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        shutil.rmtree(staging)
    except BlockingIOError:
        return
    finally:
        os.close(held)


def _zip_has_manifest(path: Path) -> bool:
    with zipfile.ZipFile(path) as archive:
        return MANIFEST_NAME in archive.namelist()
