"""Publishing the knowledge package: same bytes again, after an interruption, and after resume.

A consumer's snapshot identity is the package SHA-256, so a republication of the same run must
not move it, an interrupted publication must leave the target as it was, and a run that was
killed and resumed must package the same content as one that never stopped.
"""

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.knowledge_package import PackageError, read_package, write_package
from book_ocr.knowledge_package import build as package_build
from book_ocr.knowledge_package.archive import read_files
from book_ocr.knowledge_package.constants import IDENTITY_MEMBER
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.io import queue_path
from book_ocr.testing.knowledge_package import planted_package_run
from book_ocr.testing.synthetic_book import begin, make_registry, write_scan

_RUN_FIELDS = frozenset({"acquisition_run_id", "capture_time"})
# Members that name the run they were written from.
_RUN_ROLES = frozenset({"metadata", "identity"})
_RUNNER = CliRunner()


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return planted_package_run(tmp_path_factory.mktemp("publication"))


def _write(run: Path, out: Path, licence: str = "local-only") -> package_build.PackageResult:
    return write_package(run, out, licence, language="en")


def _leftovers(out: Path) -> list[Path]:
    staged = out.parent.glob(f".{out.name}.staging-*")
    return [*staged, *out.parent.glob(f"{out.name}.replaced")]


def test_republishing_gives_the_same_bytes_in_both_forms(planted: Path, tmp_path: Path) -> None:
    first = _write(planted, tmp_path / "book.zip")
    again = _write(planted, tmp_path / "book.zip")
    assert again.unchanged and not first.unchanged
    assert (
        again.archive_sha256
        == first.archive_sha256
        == hashlib.sha256((tmp_path / "book.zip").read_bytes()).hexdigest()
    )
    folder = _write(planted, tmp_path / "book")
    assert folder.package_sha256 == first.package_sha256 and folder.archive_sha256 is None
    assert read_files(tmp_path / "book") == read_files(tmp_path / "book.zip")
    assert _write(planted, tmp_path / "book").unchanged
    assert _leftovers(tmp_path / "book.zip") == _leftovers(tmp_path / "book") == []


def test_an_interrupted_publication_leaves_the_target_and_the_rerun_repeats_it(
    planted: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "book.zip"
    first = _write(planted, target)
    before = target.read_bytes()

    def interrupted(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("interrupted while packaging")

    with monkeypatch.context() as patch:
        patch.setattr(package_build, "review_summary", interrupted)
        with pytest.raises(RuntimeError):
            _write(planted, target, "redistributable")
        with pytest.raises(RuntimeError):
            _write(planted, tmp_path / "fresh.zip")
    assert target.read_bytes() == before and not (tmp_path / "fresh.zip").exists()
    # Each build removes its own staging directory, so nothing is left to discard.
    assert _leftovers(target) == _leftovers(tmp_path / "fresh.zip") == []
    assert _write(planted, target).unchanged
    fresh = _write(planted, tmp_path / "fresh.zip")
    assert fresh.archive_sha256 == first.archive_sha256
    assert _leftovers(target) == _leftovers(tmp_path / "fresh.zip") == []


def test_a_killed_and_resumed_run_packages_the_same_content(tmp_path: Path) -> None:
    scan = write_scan(tmp_path / "library" / "scan.pdf")
    clean = begin(scan, tmp_path / "clean", make_registry(kill=False))
    killed = begin(scan, tmp_path / "killed", make_registry(kill=True))
    resume_run(killed, registry=make_registry(kill=False))
    packages = []
    for run in (clean, killed):
        build_structure(run)
        build_review_queue(run)
        packages.append(read_package(_write(run, tmp_path / f"{run.parent.name}.zip").path))
    first, second = packages
    content = [
        {m.path: m.sha256 for m in pkg.manifest.members if m.role not in _RUN_ROLES}
        for pkg in packages
    ]
    assert content[0] == content[1]
    # The identity record names its run, as the manifest does; nothing else in it differs.
    identities = [json.loads(pkg.member(IDENTITY_MEMBER)) | {"run_id": ""} for pkg in packages]
    assert identities[0] == identities[1]
    assert first.manifest.identity == second.manifest.identity is not None
    summary = json.loads(first.member("review/summary.json"))
    assert {"unresolved", "page-failed"} <= set(summary["markers"])
    for member in first.manifest.members:
        if member.role == "metadata":
            one = json.loads(first.member(member.path))
            two = json.loads(second.member(member.path))
            # Only where and when each run happened differs (two runs may share a second).
            differing = {key for key in one if one[key] != two[key]}
            assert "acquisition_run_id" in differing and differing <= _RUN_FIELDS


def test_a_package_is_refused_for_an_unknown_class_a_bad_target_or_no_queue(
    planted: Path, tmp_path: Path
) -> None:
    with pytest.raises(ValueError, match="unknown redistribution class"):
        _write(planted, tmp_path / "book.zip", "public-domain")
    with pytest.raises(ValueError, match="inside the run"):
        _write(planted, planted / "book.zip")
    occupied = tmp_path / "notes"
    occupied.mkdir()
    (occupied / "keep.txt").write_text("mine")
    with pytest.raises(ValueError, match="not a knowledge package directory"):
        _write(planted, occupied)
    assert (occupied / "keep.txt").read_text() == "mine"
    # The run names its reference schemes relative to itself, so copy the whole planted root.
    root = tmp_path / "copy"
    shutil.copytree(planted.parents[1], root)
    copy = root / planted.relative_to(planted.parents[1])
    queue_path(copy).unlink()
    with pytest.raises(ValueError, match="no review queue"):
        _write(copy, tmp_path / "unqueued.zip")


def _rezip(source: Path, target: Path, extra: list[tuple[zipfile.ZipInfo, bytes]]) -> Path:
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w") as new:
        for info in old.infolist():
            new.writestr(info, old.read(info))
        for info, data in extra:
            new.writestr(info, data)
    return target


def test_verification_refuses_what_a_consumer_must_not_import(
    planted: Path, tmp_path: Path
) -> None:
    archive = _write(planted, tmp_path / "book.zip").path
    link = zipfile.ZipInfo("corpus/link.md")
    link.external_attr = 0o120777 << 16
    cases = {
        "refused member path": [(zipfile.ZipInfo("../escape.md"), b"x")],
        "not a regular file": [(link, b"target")],
        "duplicate member": [(zipfile.ZipInfo("ontology/book.ttl"), b"x")],
        "unlisted file": [(zipfile.ZipInfo("corpus/extra.md"), b"x")],
    }
    for message, extra in cases.items():
        with pytest.warns(UserWarning) if message == "duplicate member" else _nothing():
            bad = _rezip(archive, tmp_path / f"{len(message)}.zip", extra)
        with pytest.raises(PackageError, match=message):
            read_package(bad)
    folder = _write(planted, tmp_path / "book").path
    ontology = folder / "ontology" / "ontology.json"
    record = json.loads(ontology.read_bytes())
    ontology.write_text(json.dumps({**record, "licence": "redistributable"}))
    with pytest.raises(PackageError, match="does not match its manifest digest"):
        read_package(folder)
    data = ontology.read_bytes()
    manifest = json.loads((folder / "manifest.json").read_bytes())
    for member in manifest["members"]:
        if member["path"] == "ontology/ontology.json":
            member.update(sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
    (folder / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(PackageError, match="records class 'redistributable'"):
        read_package(folder)


class _nothing:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *_exc: object) -> None:
        return None


def test_the_commands_package_and_validate(planted: Path, tmp_path: Path) -> None:
    out = tmp_path / "book.zip"
    args = ["package", str(planted), "--out", str(out), "--licence", "local-only"]
    written = _RUNNER.invoke(book_app, [*args, "--language", "en"])
    assert written.exit_code == 0, written.output
    assert "package written" in written.output and "archive sha256" in written.output
    checked = _RUNNER.invoke(book_app, ["validate-package", str(out)])
    assert checked.exit_code == 0 and "package ok" in checked.output, checked.output
    assert read_package(out).package_sha256 in checked.output
    missing = _RUNNER.invoke(book_app, ["package", str(planted), "--out", str(out)])
    assert missing.exit_code == 2
    out.write_bytes(b"not a zip")
    refused = _RUNNER.invoke(book_app, ["validate-package", str(out)])
    assert refused.exit_code == 1 and "neither a package directory nor a ZIP" in refused.output


def test_validate_package_refuses_an_ontology_member_with_no_record_object(
    planted: Path, tmp_path: Path
) -> None:
    package = _write(planted, tmp_path / "book").path
    member = "ontology/ontology.json"
    _replace_member(package, member, b"[]")

    result = _RUNNER.invoke(book_app, ["validate-package", str(package)])
    assert result.exit_code == 1, result.exception
    assert f"{member}: expected a JSON object" in result.output


def test_validate_package_checks_the_skos_schemes_actual_rights(
    planted: Path, tmp_path: Path
) -> None:
    package = _write(planted, tmp_path / "book").path
    member = "ontology/book.ttl"
    turtle = (package / member).read_bytes()
    expected = b'dcterms:accessRights "local-only"'
    wrong_class = turtle.replace(expected, b'dcterms:accessRights "redistributable"')
    _replace_member(package, member, wrong_class + b"\n# " + expected + b"\n")

    result = _RUNNER.invoke(book_app, ["validate-package", str(package)])
    assert result.exit_code == 1, result.output
    assert f"{member}: concept scheme must declare access rights 'local-only'" in result.output


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"invalid Turtle .", "invalid SKOS Turtle"),
        (b"\xff", "invalid SKOS Turtle"),
        (b"<urn:subject> <urn:predicate> <urn:object> .", "expected one SKOS concept scheme"),
    ],
)
def test_validate_package_reports_an_invalid_skos_member(
    planted: Path, tmp_path: Path, data: bytes, message: str
) -> None:
    package = _write(planted, tmp_path / "book").path
    member = "ontology/book.ttl"
    _replace_member(package, member, data)

    result = _RUNNER.invoke(book_app, ["validate-package", str(package)])
    assert result.exit_code == 1, result.exception
    assert f"{member}: {message}" in result.output


def _replace_member(package: Path, path: str, data: bytes) -> None:
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    member = next(row for row in manifest["members"] if row["path"] == path)
    (package / path).write_bytes(data)
    member.update(sha256=hashlib.sha256(data).hexdigest(), size_bytes=len(data))
    manifest_path.write_text(json.dumps(manifest), encoding="ascii")
