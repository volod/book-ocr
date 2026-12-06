"""Copy a rendered book while preserving source-PDF and nested wiki targets."""

import os
import re
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

from book_ocr.knowledge.core.corpus.links import book_folder, scope_wikis
from book_ocr.recovery.publication.vault.constants import (
    PDF_PAGE_FRAGMENT,
    REFERENCE_FILENAME,
    SOURCE_DIRNAME,
)
from book_ocr.recovery.publication.vault.publish import Asset

_SOURCE_REFERENCE = f"{SOURCE_DIRNAME}/{REFERENCE_FILENAME}"


def stage_book(
    vault: Path, output: Path, slug: str, files: dict[str, Asset], links: dict[str, Path]
) -> None:
    prefix = book_folder(slug)
    nested = output / prefix
    scope = scope_wikis(vault, prefix)
    reference = _source_reference(vault)
    for path in sorted(vault.rglob("*")):
        relative = path.relative_to(vault)
        if relative.parts[0].startswith("."):
            continue
        rel = f"{prefix}/{relative.as_posix()}"
        if path.is_symlink():
            target = path.resolve(strict=True)
            if relative.parent != Path(SOURCE_DIRNAME) or path.suffix.lower() != ".pdf":
                raise ValueError(f"unexpected symlink in reading vault: {relative}")
            _check_target(target, output)
            links[rel] = target
        elif path.is_file():
            files[rel] = _nested_file(path, relative, vault, nested, reference, scope)


def _source_reference(vault: Path) -> Path | None:
    record = vault / _SOURCE_REFERENCE
    if record.is_file():
        return (vault / record.read_text(encoding="ascii").rstrip("\n")).resolve(strict=True)
    return None


def _nested_file(
    path: Path,
    relative: Path,
    vault: Path,
    nested: Path,
    reference: Path | None,
    scope: Callable[[str], str],
) -> Asset:
    if reference is not None and relative.as_posix() == _SOURCE_REFERENCE:
        _check_target(reference, nested.parent.parent)
        return (os.path.relpath(reference, nested) + "\n").encode("ascii")
    if path.suffix != ".md":
        return path
    original = path.read_bytes()
    text = scope(original.decode("utf-8"))
    if reference is not None:
        text = _rebase_pdf(text, reference, vault / relative.parent, nested / relative.parent)
    updated = text.encode("utf-8")
    return path if original == updated else updated


def _rebase_pdf(text: str, source: Path, original: Path, nested: Path) -> str:
    old = re.escape(os.path.relpath(source, original))
    new = quote(os.path.relpath(source, nested))
    before_fragment = rf"(?<=\]\(){old}(?=#{PDF_PAGE_FRAGMENT}=\d+\))"
    return re.sub(before_fragment, lambda _: new, text)


def _check_target(target: Path, output: Path) -> None:
    if not target.is_file() or target.is_relative_to(output):
        raise ValueError("a source PDF must exist outside the corpus output")
