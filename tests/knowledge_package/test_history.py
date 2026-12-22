"""A package continues the history its caller names, and refuses what that history cannot hold."""

import hashlib
import json
import os
import shutil
import threading
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.keys import document_file_name
from book_ocr.contracts.package import MANIFEST_NAME, case_collision
from book_ocr.knowledge_package import PackageError, read_package, write_package
from book_ocr.knowledge_package import build as package_build
from book_ocr.knowledge_package.archive import write_zip
from book_ocr.knowledge_package.build import PackageResult
from book_ocr.knowledge_package.history import load_history
from book_ocr.knowledge_package.members import describe
from book_ocr.recovery.publication.projection.history import HistoryError, HistoryState
from book_ocr.testing.knowledge_package import planted_package_run
from book_ocr.testing.project_sample import sample_run
from tests.helpers.corpus import history_path


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return planted_package_run(tmp_path_factory.mktemp("history"))


def _write(run: Path, out: Path, history: HistoryState | None = None) -> PackageResult:
    return write_package(run, out, "local-only", language="en", history=history)


@pytest.fixture(scope="module")
def package(planted: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The planted run's first package. Tests read it and never write it."""
    return _write(planted, tmp_path_factory.mktemp("package") / "book.zip").path


def _corrected(planted: Path, root: Path) -> Path:
    """The planted run with one reading corrected in place, its segmentation unchanged."""
    shutil.copytree(planted.parents[1], root)
    run = root / planted.relative_to(planted.parents[1])
    changed = 0
    for path in run.glob("pages/p0001/**/*.json"):
        text = path.read_text(encoding="utf-8")
        fixed = text.replace("hosts most crewed flights", "hosts many crewed flights")
        changed += fixed != text
        path.write_text(fixed, encoding="utf-8")
    assert changed
    return run


@pytest.fixture(scope="module")
def corrected(planted: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _corrected(planted, tmp_path_factory.mktemp("corrected") / "book")


def test_a_later_package_extends_the_history_it_is_given(
    planted: Path, corrected: Path, tmp_path: Path
) -> None:
    target = tmp_path / "book.zip"
    first = _write(planted, target)
    before = target.read_bytes()
    with pytest.raises(HistoryError, match="name it as the previous history"):
        _write(corrected, target)
    assert target.read_bytes() == before
    second = _write(corrected, target, load_history(target))
    old, new = first.history.record, second.history.record
    assert new.parts == old.parts
    assert new.publications[: len(old.publications)] == old.publications
    (added,) = new.publications[len(old.publications) :]
    assert added.previous in old.current
    package = read_package(target)
    documents = {m.path for m in package.manifest.members if m.role == "document"}
    assert f"corpus/{document_file_name(added.revision)}" in documents
    assert len(documents) == len(old.current)
    # The earlier package is a state this history passed through, not one it can return to.
    with pytest.raises(HistoryError, match="does not continue"):
        _write(planted, target)


def test_the_history_is_a_package_or_a_projections_record(planted: Path, tmp_path: Path) -> None:
    archive = _write(planted, tmp_path / "book.zip")
    folder = _write(planted, tmp_path / "book")
    state = load_history(archive.path)
    assert state == load_history(folder.path) == archive.history
    assert load_history(history_path(folder.path / "corpus")) == state
    other = sample_run(tmp_path / "other")
    with pytest.raises((HistoryError, PackageError, ValueError)):
        load_history(other)


def test_the_command_names_the_previous_package(
    planted: Path, corrected: Path, tmp_path: Path
) -> None:
    target = tmp_path / "book.zip"
    _write(planted, target)
    args = ["package", str(corrected), "--out", str(target), "--licence", "local-only"]
    args += ["--language", "en"]
    refused = CliRunner().invoke(book_app, args)
    assert refused.exit_code == 2 and "--history" in " ".join(refused.stderr.split())
    named = CliRunner().invoke(book_app, [*args, "--history", str(target)])
    assert named.exit_code == 0, named.output


def _repack(source: Path, target: Path, change: Callable[[dict[str, bytes]], None]) -> Path:
    """A package directory with changed members and a manifest that lists what they are now."""
    files = dict(read_package(source).files)
    manifest = json.loads(files.pop(MANIFEST_NAME))
    change(files)
    manifest["members"] = [
        describe(name, data).model_dump(mode="json") for name, data in sorted(files.items())
    ]
    files[MANIFEST_NAME] = (json.dumps(manifest) + "\n").encode()
    for name, data in files.items():
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        (target / name).write_bytes(data)
    return target


def _one(files: dict[str, bytes], prefix: str) -> str:
    return next(name for name in sorted(files) if name.startswith(f"corpus/{prefix}"))


def _edit(files: dict[str, bytes], name: str, change: Callable[[dict[str, object]], None]) -> None:
    payload = json.loads(files[name])
    change(payload)
    files[name] = (json.dumps(payload) + "\n").encode()


def _without_history(files: dict[str, bytes]) -> None:
    del files[_one(files, "publication-history-")]


def _without_descriptor(files: dict[str, bytes]) -> None:
    del files[_one(files, "segmentation-")]


def _stray_descriptor(files: dict[str, bytes]) -> None:
    name = _one(files, "segmentation-")
    data = files[name].replace(b'"p0001-b0001"', b'"p0001-b9999"')
    files[f"corpus/segmentation-{hashlib.sha256(data).hexdigest()}.json"] = data


def _changed_document(files: dict[str, bytes]) -> None:
    name = next(name for name in sorted(files) if name.endswith(".md"))
    files[name] += b"added\n"


def _dropped_current(files: dict[str, bytes]) -> None:
    def drop(payload: dict[str, object]) -> None:
        current = payload["current"]
        assert isinstance(current, list)
        current.pop()

    _edit(files, _one(files, "publication-history-"), drop)


def _wrong_publication(files: dict[str, bytes]) -> None:
    name = next(name for name in sorted(files) if name.endswith(".md.metadata.json"))
    _edit(files, name, lambda payload: payload.update(publication=None))


def _carriage_returns(files: dict[str, bytes]) -> None:
    files["review/summary.json"] = files["review/summary.json"].replace(b"\n", b"\r\n")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (_without_history, "needs exactly one publication history"),
        (_without_descriptor, "which is missing"),
        (_stray_descriptor, "a segmentation the history does not name"),
        (_changed_document, "is not the text its key names"),
        (_dropped_current, "is not a current document of the history"),
        (_wrong_publication, "names another publication"),
        (_carriage_returns, "has a carriage return"),
    ],
)
def test_a_corpus_that_its_history_does_not_support_is_refused(
    package: Path, tmp_path: Path, change: Callable[[dict[str, bytes]], None], message: str
) -> None:
    with pytest.raises(PackageError, match=message):
        read_package(_repack(package, tmp_path / "changed", change))


_PART = "bdoc-100f0b8919588ec6be8859395a42cda6"
_ABSENT = "book-101a38de5dd0892fac8dfc3d5cad105c"
_UNKNOWN_CODE = "book-1ff" + _ABSENT.removeprefix("book-101")


@pytest.mark.parametrize("member", ["ontology/ontology.json", "ontology/graph.json"])
@pytest.mark.parametrize(
    ("value", "message"),
    [
        (_PART, "is refused (reference.kind)"),
        (_ABSENT, "names no document of this package"),
        (_ABSENT + ".md", "is refused (codec."),
        ("book-0123456789abcdef-0123456789abcdef.md", "is refused (codec.legacy)"),
        (_UNKNOWN_CODE, "is refused (registry.unknown_kind)"),
    ],
)
def test_a_reference_of_another_kind_or_document_is_refused(
    package: Path, tmp_path: Path, member: str, value: str, message: str
) -> None:

    def redirect(files: dict[str, bytes]) -> None:
        document = next(name for name in sorted(files) if name.endswith(".md"))
        key = document.removeprefix("corpus/").removesuffix(".md")
        text = files[member].decode()
        cited = key if key in text else text.split('"doc_id": "', 1)[1].split('"', 1)[0]
        files[member] = text.replace(cited, value).encode()

    with pytest.raises(PackageError) as refused:
        read_package(_repack(package, tmp_path / "changed", redirect))
    assert message in str(refused.value) and member in str(refused.value)


def test_a_span_past_the_end_and_a_sidecar_of_another_document_are_refused(
    package: Path, tmp_path: Path
) -> None:

    def stretch(files: dict[str, bytes]) -> None:
        def move(payload: dict[str, object]) -> None:
            concepts = payload["concepts"]
            assert isinstance(concepts, list)
            concepts[0]["evidence"][0]["char_end"] = 10**9

        _edit(files, "ontology/ontology.json", move)

    def swap(files: dict[str, bytes]) -> None:
        one, two = [name for name in sorted(files) if name.endswith(".md.references.json")][:2]
        files[one], files[two] = files[two], files[one]

    for name, change, message in (
        ("long", stretch, "past the end of document"),
        ("swapped", swap, "the sidecar names another document"),
    ):
        with pytest.raises(PackageError, match=message):
            read_package(_repack(package, tmp_path / name, change))


def test_members_that_differ_only_by_case_are_refused_on_both_sides(
    package: Path, tmp_path: Path
) -> None:
    assert case_collision(["corpus/a.md", "corpus/b.md"]) is None
    files = dict(read_package(package).files)
    document = next(name for name in sorted(files) if name.endswith(".md"))
    twin = document.replace("corpus/book-", "corpus/Book-")
    with pytest.raises(ValueError, match="differ only by case"):
        write_zip({**files, twin: files[document]}, tmp_path / "written.zip")
    assert not (tmp_path / "written.zip").exists()
    with zipfile.ZipFile(tmp_path / "read.zip", "w") as archive:
        for name, data in {**files, twin: files[document]}.items():
            archive.writestr(name, data)
    with pytest.raises(PackageError, match="differ only by case"):
        read_package(tmp_path / "read.zip")


def test_builds_of_one_target_stage_apart_and_only_one_history_wins(
    planted: Path, corrected: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "book.zip"
    base = _write(planted, target)
    ready = threading.Barrier(2)
    stages: list[Path] = []
    summary = package_build.review_summary

    def meet(*args: object, **kwargs: object) -> object:
        stages.append(args[1])  # type: ignore[arg-type]
        ready.wait(30)
        return summary(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(package_build, "review_summary", meet)
    outcomes: dict[str, object] = {}

    def build(name: str, run: Path) -> None:
        try:
            outcomes[name] = _write(run, target, base.history)
        except HistoryError as exc:
            outcomes[name] = exc

    writers = [
        threading.Thread(target=build, args=("unchanged", planted)),
        threading.Thread(target=build, args=("corrected", corrected)),
    ]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join(60)
    assert len({path.parent for path in stages}) == 2
    done = outcomes["corrected"]
    assert isinstance(done, PackageResult)
    # Whichever finishes last, the target holds the correction: the other extends or is refused.
    assert load_history(target) == done.history
    assert isinstance(outcomes["unchanged"], (PackageResult, HistoryError))
    assert not list(tmp_path.glob(".book.zip.staging-*"))


def test_a_killed_builds_leftovers_are_cleared_and_a_moved_target_is_put_back(
    planted: Path, tmp_path: Path
) -> None:
    target = tmp_path / "book"
    first = _write(planted, target)
    abandoned = tmp_path / ".book.staging-killed"
    (abandoned / "package").mkdir(parents=True)
    (abandoned / "package" / "half.json").write_text("{")
    other = tmp_path / ".other.staging-running"
    other.mkdir()
    # A build killed between its two renames leaves the target only under the replaced name.
    os.replace(target, tmp_path / "book.replaced")
    again = _write(planted, target)
    assert again.unchanged and again.package_sha256 == first.package_sha256
    assert not abandoned.exists() and other.is_dir()
    assert not (tmp_path / "book.replaced").exists()


def test_a_target_whose_history_cannot_be_read_is_kept(planted: Path, tmp_path: Path) -> None:
    target = tmp_path / "book"
    _write(planted, target)
    (history,) = (target / "corpus").glob("publication-history-*.json")
    history.unlink()
    with pytest.raises(ValueError, match="is kept: its publication history cannot be verified"):
        _write(planted, target)
    assert not history.exists() and (target / MANIFEST_NAME).is_file()
