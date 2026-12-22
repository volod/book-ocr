"""The package's two forms: a directory and a deterministic, stored ZIP of the same files.

A reader refuses what a consumer's unpacker refuses: an absolute or parent path, a link, a
duplicate name, two names that differ only by case, and an entry that is not a regular file.
"""

import re
import zipfile
from collections.abc import Mapping
from pathlib import Path

from book_ocr.contracts.package import MANIFEST_NAME, MEMBER_PATH_PATTERN, case_collision
from book_ocr.knowledge_package.constants import (
    ZIP_FILE_MODE,
    ZIP_FILE_TYPE_MASK,
    ZIP_REGULAR_FILE,
    ZIP_TIMESTAMP,
    ZIP_UNIX_SYSTEM,
)
from book_ocr.knowledge_package.members import staged_files

_MEMBER_PATH = re.compile(MEMBER_PATH_PATTERN)


def write_zip(files: Mapping[str, bytes], target: Path) -> None:
    """Write ``files`` as a stored ZIP: manifest first, then path order, fixed metadata."""
    clash = case_collision(sorted(files))
    if clash:
        raise ValueError(f"members {clash[0]!r} and {clash[1]!r} differ only by case")
    order = [MANIFEST_NAME, *sorted(name for name in files if name != MANIFEST_NAME)]
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in order:
            info = zipfile.ZipInfo(name, date_time=ZIP_TIMESTAMP)
            info.create_system = ZIP_UNIX_SYSTEM
            info.external_attr = ZIP_FILE_MODE << 16
            info.compress_type = zipfile.ZIP_STORED
            archive.writestr(info, files[name])


def read_files(path: Path) -> dict[str, bytes]:
    """Every file of the package at ``path`` -- a directory or a ZIP -- by its member path."""
    if path.is_dir() and not path.is_symlink():
        files = staged_files(path)
    elif path.is_file() and zipfile.is_zipfile(path):
        files = _zip_files(path)
    else:
        raise ValueError(f"{path} is neither a package directory nor a ZIP")
    bad = [name for name in files if not _MEMBER_PATH.fullmatch(name)]
    if bad:
        raise ValueError(f"{path}: refused member path {bad[0]!r}")
    clash = case_collision(sorted(files))
    if clash:
        raise ValueError(f"{path}: members {clash[0]!r} and {clash[1]!r} differ only by case")
    return files


def _zip_files(path: Path) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            name = info.filename
            if name in files:
                raise ValueError(f"{path}: duplicate member {name!r}")
            if not _MEMBER_PATH.fullmatch(name):
                raise ValueError(f"{path}: refused member path {name!r}")
            # A ZIP made without Unix file-type bits (a DOS or Windows tool) names a plain file;
            # type bits that name anything else -- a link, a device -- are refused.
            file_type = (info.external_attr >> 16) & ZIP_FILE_TYPE_MASK
            if info.is_dir() or (file_type and file_type != ZIP_REGULAR_FILE):
                raise ValueError(f"{path}: member {name!r} is not a regular file")
            files[name] = archive.read(info)
    return files
