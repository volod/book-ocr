"""Build a complete vault beside its destination, then install it."""

import errno
import fcntl
import os
import shutil
import stat
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from book_ocr.recovery.pipeline.constants import PARTIAL_SUFFIX, TRASH_SUFFIX
from book_ocr.recovery.preprocess.images import encode_png, read_pixels
from book_ocr.recovery.publication.vault.constants import (
    ASSETS_DIRNAME,
    CONTENT_DIRNAME,
    METADATA_DIRNAME,
    REVIEW_DIRNAME,
    SOURCE_DIRNAME,
)
from book_ocr.recovery.publication.vault.swap import install_tree, recover_tree

_LINK_UNAVAILABLE = {errno.EXDEV, errno.EPERM, errno.EOPNOTSUPP, errno.EMLINK}
_COMPARE_CHUNK = 1024 * 1024
_READ_ONLY = stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH
# The Obsidian app keeps its settings and installed plugins here. It is the operator's state,
# not a rendering of the ledger, so a re-render carries it over instead of deleting it.
OBSIDIAN_SETTINGS_DIRNAME = ".obsidian"
_DIRECTORIES = (
    CONTENT_DIRNAME,
    ASSETS_DIRNAME,
    REVIEW_DIRNAME,
    METADATA_DIRNAME,
    SOURCE_DIRNAME,
)


@dataclass(frozen=True)
class Crop:
    source: Path
    box: tuple[int, int, int, int]


type Asset = bytes | Path | Crop


def publish(
    dest: Path,
    files: dict[str, Asset],
    links: dict[str, Path],
    *,
    reuse_unchanged: bool = False,
    check_destination: Callable[[Path], None] | None = None,
    check_staged: Callable[[Path], None] | None = None,
) -> None:
    """Replace `dest` with `files` and symlinks. `links` values are absolute targets."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = dest.with_name(f".{dest.name}{PARTIAL_SUFFIX}")
    previous = dest.with_name(f".{dest.name}{TRASH_SUFFIX}")
    parent = os.open(dest.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        # Lock the containing directory so a retry cannot remove an active publisher's staging.
        fcntl.flock(parent, fcntl.LOCK_EX)
        if check_destination is not None:
            check_destination(dest if dest.exists() else previous)
        try:
            recover_tree(temp, dest, previous)
            _write_tree(temp, files, links, dest if reuse_unchanged else None)
            if check_staged is not None:
                check_staged(temp)
            _keep_settings(dest, temp)
            install_tree(parent, temp, dest, previous)
        except Exception:
            shutil.rmtree(temp, ignore_errors=True)
            raise
    finally:
        os.close(parent)


def _keep_settings(dest: Path, temp: Path) -> None:
    settings = dest / OBSIDIAN_SETTINGS_DIRNAME
    if settings.is_dir() and not settings.is_symlink():
        shutil.copytree(settings, temp / OBSIDIAN_SETTINGS_DIRNAME, symlinks=True)


def _write_tree(
    temp: Path, files: dict[str, Asset], links: dict[str, Path], old: Path | None
) -> None:
    temp.mkdir(mode=0o700)
    pixels = lru_cache(maxsize=1)(read_pixels)
    for name in _DIRECTORIES:
        (temp / name).mkdir()
    for rel, data in files.items():
        path = temp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if old is not None and _reuse(old / rel, path, data):
            continue
        if isinstance(data, Path):
            shutil.copyfile(data, path)
        elif isinstance(data, Crop):
            x0, y0, x1, y1 = data.box
            path.write_bytes(encode_png(pixels(data.source)[y0:y1, x0:x1]))
        else:
            path.write_bytes(data)
        if path.suffix == ".pdf":
            os.chmod(path, _READ_ONLY)
    for rel, target in links.items():
        path = temp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target)


def _reuse(previous: Path, dest: Path, data: Asset) -> bool:
    if previous.is_symlink() or not previous.is_file() or isinstance(data, Crop):
        return False
    same = _same_file(previous, data) if isinstance(data, Path) else previous.read_bytes() == data
    if not same:
        return False
    # Linking in staging keeps both the old tree and the unchanged file's mtime until install.
    try:
        os.link(previous, dest)
    except OSError as exc:
        if exc.errno not in _LINK_UNAVAILABLE:
            raise
        shutil.copy2(previous, dest)
    return True


def _same_file(left: Path, right: Path) -> bool:
    if left.stat().st_size != right.stat().st_size:
        return False
    with left.open("rb") as first, right.open("rb") as second:
        for chunk in iter(lambda: first.read(_COMPARE_CHUNK), b""):
            if chunk != second.read(_COMPARE_CHUNK):
                return False
        return not second.read(1)
