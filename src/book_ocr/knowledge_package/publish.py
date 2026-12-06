"""Move a staged package into place without ever replacing something that is not a package."""

import os
import shutil
import zipfile
from collections.abc import Mapping
from pathlib import Path

from book_ocr.contracts.package import MANIFEST_NAME
from book_ocr.knowledge_package.archive import write_zip
from book_ocr.knowledge_package.constants import PARTIAL_SUFFIX, ZIP_SUFFIX
from book_ocr.knowledge_package.members import staged_files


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


def publish_zip(files: Mapping[str, bytes], out: Path) -> bool:
    """Write the ZIP beside ``out`` and move it into place; report whether nothing changed."""
    partial = out.with_name(out.name + PARTIAL_SUFFIX)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_zip(files, partial)
    if out.is_file() and out.read_bytes() == partial.read_bytes():
        partial.unlink()
        return True
    os.replace(partial, out)
    return False


def publish_directory(staging: Path, out: Path, replaced: Path) -> bool:
    """Swap the staged directory in for ``out``; an identical package stays where it is."""
    if out.is_dir() and staged_files(out) == staged_files(staging):
        shutil.rmtree(staging)
        return True
    if out.exists():
        os.replace(out, replaced)
    os.replace(staging, out)
    if replaced.exists():
        shutil.rmtree(replaced)
    return False


def _zip_has_manifest(path: Path) -> bool:
    with zipfile.ZipFile(path) as archive:
        return MANIFEST_NAME in archive.namelist()
