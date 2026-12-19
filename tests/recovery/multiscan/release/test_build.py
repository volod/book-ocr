"""Exercise delivery from the two synthetic scans without a model."""

import hashlib
from pathlib import Path
from zipfile import ZipFile

import pymupdf
import pytest

from book_ocr.knowledge_package import write_package
from book_ocr.recovery.multiscan.merge import merge_results
from book_ocr.recovery.multiscan.release.archive import publish
from book_ocr.recovery.multiscan.release.build import build_release
from book_ocr.recovery.multiscan.release.reading import plain
from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.vault.build import build_vault
from book_ocr.testing.multiscan import multiscan_registry


def test_offline_release(worn_and_clean: tuple[Path, Path], tmp_path: Path) -> None:
    result = tmp_path / "merged"
    outcome = merge_results(worn_and_clean, result, registry=multiscan_registry())
    run = outcome.run_dir
    assert run
    vault = build_vault(run)
    assert validate_book(vault, run).ok
    write_package(run, result / "knowledge.zip", "local-only")
    from book_ocr.recovery.multiscan.release.build import _labels
    from book_ocr.recovery.publication.vault.load import load_book

    book = load_book(run)
    source = book.structure.pages[0].printed
    slot = outcome.plan.pages[0].model_copy(update={"printed": "xvi"})
    plan = outcome.plan.model_copy(update={"pages": [slot, *outcome.plan.pages[1:]]})
    assert _labels(book, plan).structure.pages[0].printed == "xvi"
    assert book.structure.pages[0].printed == source
    target = build_release(result, tmp_path / "result.zip")
    with ZipFile(target) as z:
        guide = z.read("Recovery/README.md").decode()
        assert "No approval recorded" in guide and "Scan 2" in guide
        assert "Open folder as vault" in " ".join(guide.split())
        assert "Recovery/Reader/index.html" in z.namelist()
        assert (
            z.read("Recovery/Vault/source/merged.pdf")
            == (result / "source/merged.pdf").read_bytes()
        )
        with pymupdf.open(stream=z.read("Recovery/Book/Searchable.pdf"), filetype="pdf") as pdf:
            assert len(pdf) == len(outcome.plan.pages) and pdf.get_toc()
        for line in z.read("Recovery/SHA256SUMS").decode().splitlines():
            digest, name = line.split("  ", 1)
            assert hashlib.sha256(z.read("Recovery/" + name)).hexdigest() == digest
    original = target.read_bytes()
    (vault / "00_Table_of_Contents.md").unlink()
    with pytest.raises(ValueError, match="Incomplete vault"):
        build_release(result, target)
    assert target.read_bytes() == original


def test_archive_rejects_unsafe_members_and_preserves_previous(tmp_path: Path) -> None:
    dest = tmp_path / "release.zip"
    dest.write_bytes(b"old")
    for key in ("../escape", "/escape", "folder\\escape"):
        with pytest.raises(ValueError, match="Unsafe"):
            publish({key: b"bad"}, dest)
    assert dest.read_bytes() == b"old"


def test_table_and_math_text() -> None:
    assert plain("0 < x < 9 and y > 1") == "0 < x < 9 and y > 1"
    assert plain("<table><tr><td>A</td><td>B &amp; C</td></tr></table>") == "A\tB & C"
