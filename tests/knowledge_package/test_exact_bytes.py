"""One package from one set of inputs: a CRLF platform and CRLF readings change no byte."""

from collections.abc import Callable
from datetime import UTC, datetime, tzinfo
from pathlib import Path

import pytest

from book_ocr.knowledge.taxonomy.build import align_taxonomy
from book_ocr.knowledge_package import read_package, write_package
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline import config, runner
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.testing import ontology_pages
from book_ocr.testing.taxonomy_scheme import planted_schemes
from tests.helpers.line_endings import crlf_text_files


class _Clock(datetime):
    @classmethod
    def now(cls, tz: tzinfo | None = None) -> "_Clock":
        return cls(2026, 1, 1, tzinfo=tz or UTC)


def _package(root: Path, patch: pytest.MonkeyPatch, prepare: Callable[[], None]) -> Path:
    """The planted book's package, with the run id and the clock pinned as inputs."""
    for name in ("library", "schemes"):
        (root / name).mkdir(parents=True)
    pdf = ontology_pages.ontology_pdf(root / "library" / "planted.pdf")
    schemes = planted_schemes(root / "schemes")
    patch.setattr(config, "datetime", _Clock)
    patch.setattr(runner, "new_run_dir", lambda out: ("planted00001", out / "planted"))
    prepare()
    run = ontology_pages.ontology_run(pdf, root / "runs")
    build_structure(run)
    align_taxonomy(run, schemes)
    build_review_queue(run)
    return write_package(run, root / "planted.zip", "local-only", language="en").path


def test_a_crlf_platform_and_crlf_readings_write_the_same_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    layout = ontology_pages.layout

    def windows_layout() -> dict[int, tuple[ontology_pages.Region, ...]]:
        return {
            page: tuple((*row[:-1], row[-1].replace("\n", "\r\n")) for row in rows)
            for page, rows in layout().items()
        }

    def windows() -> None:
        crlf_text_files(monkeypatch)
        monkeypatch.setattr(ontology_pages, "layout", windows_layout)

    assert any("\r\n" in row[-1] for rows in windows_layout().values() for row in rows)
    with monkeypatch.context() as patch:
        unix = _package(tmp_path / "unix", patch, lambda: None)
    other = _package(tmp_path / "windows", monkeypatch, windows)
    assert any(b"\r\n" in path.read_bytes() for path in (tmp_path / "windows").rglob("*.jsonl"))
    one, two = read_package(unix), read_package(other)
    assert one.files.keys() == two.files.keys()
    assert [name for name in one.files if one.files[name] != two.files[name]] == []
    assert unix.read_bytes() == other.read_bytes()
