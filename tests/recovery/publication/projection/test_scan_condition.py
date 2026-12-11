"""The scan condition: the vault's defect findings as one record in the projection and package.

The planted book's scan repeats five pages and lacks three printed pages with a contents chapter
inside them. Its package must name each copy with its first copy and the gap with its printed
range and chapter, exactly as the vault tells a reader, and refuse a record about another book.
"""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import pytest
from jsonschema.validators import validator_for

from book_ocr.contracts.catalog import schema_exports
from book_ocr.contracts.package import MANIFEST_NAME
from book_ocr.contracts.projection import LOCAL_ONLY, REDISTRIBUTABLE
from book_ocr.contracts.scan_condition import (
    SCAN_CONDITION_SCHEMA_ID,
    ScanCondition,
    ScanDefect,
    scan_condition_name,
)
from book_ocr.knowledge_package import KnowledgePackage, PackageError, read_package, write_package
from book_ocr.knowledge_package.members import scan_condition_member
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.published import published_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.publication.vault.defects.scan_defects import scan_condition
from book_ocr.recovery.publication.vault.defects.types import defect
from book_ocr.recovery.publication.vault.notes.page_index import PAGE_INDEX_FILENAME
from book_ocr.testing.project_sample import sample_run
from book_ocr.testing.scan_condition_pages import (
    GAP_BEFORE_PDF,
    GAP_CHAPTER,
    GAP_CHAPTER_PRINTED,
    GAP_PDF,
    GAP_PRINTED,
    PAGES,
    REPEATED,
    condition_registry,
    condition_run,
)


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return condition_run(tmp_path_factory.mktemp("condition"))


@pytest.fixture(scope="module")
def package(run: Path, tmp_path_factory: pytest.TempPathFactory) -> KnowledgePackage:
    out = tmp_path_factory.mktemp("published") / "condition.zip"
    return read_package(write_package(run, out, LOCAL_ONLY, language="en").path)


def _member(package: KnowledgePackage) -> str:
    return scan_condition_member(package.manifest.source.sha256)


def _record(package: KnowledgePackage) -> ScanCondition:
    return ScanCondition.model_validate_json(package.member(_member(package)))


def test_the_package_names_each_copy_with_its_first_copy_and_the_gap_with_its_chapter(
    package: KnowledgePackage,
) -> None:
    record = _record(package)
    copies = {row.pdf_page: row.other_pdf_page for row in record.defects if row.kind == "duplicate"}
    assert copies == REPEATED
    gaps = [row for row in record.defects if row.kind == "missing-pages"]
    assert [(g.pdf_page, g.other_pdf_page, g.printed_first, g.printed_last) for g in gaps] == [
        (GAP_PDF, GAP_BEFORE_PDF, *GAP_PRINTED)
    ]
    chapters = [row for row in record.defects if row.kind == "missing-chapter"]
    assert [(c.pdf_page, c.title, c.printed_first) for c in chapters] == [
        (GAP_PDF, GAP_CHAPTER, GAP_CHAPTER_PRINTED)
    ]
    assert record.counts == {"duplicate": len(REPEATED), "missing-pages": 1, "missing-chapter": 1}
    assert all(row.severity == "warning" for row in record.defects)
    manifest = package.manifest
    assert (record.source_sha256, record.page_count, record.licence) == (
        manifest.source.sha256,
        PAGES,
        LOCAL_ONLY,
    )
    (member,) = [m for m in manifest.members if m.role == "scan-condition"]
    assert member.path == f"corpus/scan-condition-{manifest.source.sha256}.json"
    assert (member.role, member.schema_id) == ("scan-condition", SCAN_CONDITION_SCHEMA_ID)
    version = next(c.schema_version for c in manifest.contracts if c.schema_id == member.schema_id)
    schema = json.loads(schema_exports()[f"{SCAN_CONDITION_SCHEMA_ID}/{version}.schema.json"])
    validator_for(schema)(schema).validate(json.loads(package.member(member.path)))


def test_the_record_is_what_the_vault_tells_its_reader(
    run: Path, package: KnowledgePackage, tmp_path: Path
) -> None:
    own = scan_condition(published_book(run))
    assert own.defects == _record(package).defects and own.licence is None
    assert own.document_citation == _record(package).document_citation is not None
    vault = build_vault(run, RenderOptions(output=tmp_path / "vault"))
    notes = "\n".join(path.read_text("utf-8") for path in sorted(vault.rglob("*.md")))
    # The copies are unnumbered (see the fixture); each note's callout names its own run.
    assert "unnumbered (PDF 7-8) repeat pp. 1-2 (PDF 2-3): the scan holds these pages" in notes
    assert "unnumbered (PDF 9-11) repeat pp. 3-5 (PDF 4-6): the scan holds these pages" in notes
    assert "Printed pp. 6-8 are not in the scan. They belong between p. 5 (PDF 6) and" in notes
    assert "Chapter 3 Power, which the contents lists from p. 7, falls in those missing" in notes
    pages = (vault / PAGE_INDEX_FILENAME).read_text("utf-8")
    assert "| pp. 6-8 | - | not in the scan; holds chapter 3 Power | - | missing |" in pages


def test_each_book_projected_into_one_corpus_keeps_its_own_record(
    run: Path, package: KnowledgePackage, tmp_path: Path
) -> None:
    out = tmp_path / "corpus"
    project_corpus(run, out, REDISTRIBUTABLE)
    other = sample_run(tmp_path / "other")
    project_corpus(other, out, LOCAL_ONLY)
    names = sorted(path.name for path in out.glob("scan-condition-*.json"))
    digests = (package.manifest.source.sha256, read_config(other).source.sha256)
    assert names == sorted(scan_condition_name(digest) for digest in digests)
    record = ScanCondition.model_validate_json((out / scan_condition_name(digests[0])).read_bytes())
    assert record.licence == REDISTRIBUTABLE
    assert record.defects == _record(package).defects


def test_republishing_after_a_resume_repeats_the_package_byte_for_byte(
    run: Path, package: KnowledgePackage, tmp_path: Path
) -> None:
    target = tmp_path / "again.zip"
    first = write_package(run, target, LOCAL_ONLY, language="en")
    resume_run(run, registry=condition_registry())
    again = write_package(run, target, LOCAL_ONLY, language="en")
    assert again.unchanged and again.archive_sha256 == first.archive_sha256
    assert first.package_sha256 == package.package_sha256


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"page_count": PAGES + 10}, f"counts {PAGES + 10} pages, not the source's {PAGES}"),
        ({"source_sha256": "0" * 64}, "describes another source"),
        ({"pdf_page": PAGES + 1}, f"names a page past the source's {PAGES}"),
    ],
)
def test_verification_refuses_a_record_about_another_scan(
    run: Path, tmp_path: Path, change: dict[str, object], message: str
) -> None:
    folder = write_package(run, tmp_path / "book", LOCAL_ONLY, language="en").path
    member_path = scan_condition_member(read_config(run).source.sha256)
    path = folder / member_path
    record = json.loads(path.read_bytes())
    if "pdf_page" in change:
        record["defects"][-1]["pdf_page"] = change["pdf_page"]
    else:
        record.update(change)
    data = json.dumps(record).encode("utf-8")
    path.write_bytes(data)
    manifest = json.loads((folder / MANIFEST_NAME).read_bytes())
    for member in manifest["members"]:
        if member["path"] == member_path:
            member.update(sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(PackageError, match=message):
        read_package(folder)


def test_a_package_needs_its_one_scan_condition_named_for_its_source(
    run: Path, tmp_path: Path
) -> None:
    folder = write_package(run, tmp_path / "book", LOCAL_ONLY, language="en").path
    manifest = json.loads((folder / MANIFEST_NAME).read_bytes())
    (row,) = [m for m in manifest["members"] if m["role"] == "scan-condition"]
    renamed = f"corpus/scan-condition-{'0' * 64}.json"
    (folder / row["path"]).rename(folder / renamed)
    row["path"] = renamed
    manifest["members"].sort(key=lambda member: member["path"])
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(PackageError, match="is not named for the package's source"):
        read_package(folder)
    manifest["members"].remove(row)
    (folder / renamed).unlink()
    (folder / MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(PackageError, match="0 scan-condition members, not one"):
        read_package(folder)


def _condition(*rows: ScanDefect, counts: dict[str, int] | None = None) -> ScanCondition:
    found: dict[str, int] = {}
    for row in rows:
        found[row.kind] = found.get(row.kind, 0) + 1
    return ScanCondition(
        source_sha256="a" * 64,
        page_count=20,
        document_citation="Untitled book. [scan aaaaaaaa].",
        counts=found if counts is None else counts,
        defects=list(rows),
    )


def test_the_contract_refuses_rows_that_do_not_fit_their_kind() -> None:
    gap = defect("missing-pages", 8, 7, (18, 30))
    assert _condition(gap, defect("missing-chapter", 8, 7, (20, 20), title="4 Power")).counts
    rows: dict[str, Callable[[], object]] = {
        "is warning, not info": lambda: ScanDefect(kind="dark", pdf_page=3, severity="info"),
        "first copy comes before it": lambda: defect("duplicate", 3, 5),
        "other_pdf_page does not fit": lambda: defect("blank", 3, 2),
        "printed range is reversed": lambda: defect("missing-pages", 8, 7, (30, 18)),
        "title does not fit": lambda: defect("missing-chapter", 8, 7, (20, 20)),
        "names a copy, not the first copy": lambda: _condition(
            defect("duplicate", 5, 2), defect("duplicate", 9, 5)
        ),
        "names no gap it falls in": lambda: _condition(
            gap, defect("missing-chapter", 8, 7, (31, 31), title="5 Heat")
        ),
        "do not add up": lambda: _condition(gap, counts={"missing-pages": 2}),
        "listed by PDF page": lambda: _condition(defect("blank", 9), defect("blank", 4)),
        "past the source's 20": lambda: _condition(defect("blank", 21)),
    }
    for message, build in rows.items():
        with pytest.raises(ValueError, match=message):
            build()
