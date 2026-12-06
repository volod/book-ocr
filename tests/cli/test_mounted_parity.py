"""A consumer's mount may set the data root and must change nothing a run publishes.

Stage 2 promises that `book_app`, mounted under a consumer's CLI with a callback that points
`DATA_DIR` somewhere else, writes the same run, vault, and corpus as the library's own command.
The consumer pins its own mount; this pins the library half: no published byte may depend on the
data root or on the command path, apart from the run identity and the wall clock.
"""

import json
import os
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.cli.context import set_stage_registry
from book_ocr.contracts.markers import MARKER_PREFIX
from book_ocr.testing.synthetic_book import make_registry, stage_specs, write_scan

_RUNNER = CliRunner()
_DATA_DIR = "DATA_DIR"
# Where and when a run happened: the wall clock and the absolute run directory.
_WALL_CLOCK = frozenset({"created_at", "duration_s", "ts", "capture_time", "run_dir"})
_RUN_ID = b"<run-id>"


def _driver(data_root: Path | None) -> typer.Typer:
    """The library's app under a parent that supplies the planted engines.

    With a data root, the parent mounts it the way a consumer does: a mount callback that sets
    `DATA_DIR` and adds nothing else.
    """
    registry = make_registry(kill=False)
    driver = typer.Typer()

    @driver.callback()
    def supply_registry(ctx: typer.Context) -> None:
        set_stage_registry(ctx, registry)

    def set_data_root() -> None:
        if data_root is not None:
            os.environ[_DATA_DIR] = str(data_root)

    driver.add_typer(book_app, name="book-ocr", callback=set_data_root)
    return driver


def _publish(scan: Path, root: Path, data_root: Path | None) -> Path:
    driver = _driver(data_root)

    def invoke(*args: str | Path) -> None:
        result = _RUNNER.invoke(driver, ["book-ocr", *(str(arg) for arg in args)])
        assert result.exit_code == 0, (args, result.output, result.exception)

    root.mkdir(parents=True)
    config = root / "book.json"
    config.write_text(json.dumps({"stages": [spec.model_dump() for spec in stage_specs()]}))
    invoke("run", scan, "--out-dir", root / "runs", "--config", config)
    (run,) = (root / "runs").iterdir()
    invoke("review-queue", "build", run)
    invoke("structure", run)
    invoke("render", run, "--output", root / "vault", "--slug", "scan")
    invoke("validate", root / "vault", "--run", run)
    invoke("project", run, "--out", root / "corpus", "--licence", "local-only", "--slug", "scan")
    return root


def _scrub(value: object) -> object:
    if isinstance(value, dict):
        return {key: _scrub(item) for key, item in value.items() if key not in _WALL_CLOCK}
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def _bytes(path: Path, run_id: bytes) -> bytes:
    data = path.read_bytes().replace(run_id, _RUN_ID)
    if path.suffix == ".json":
        return json.dumps(_scrub(json.loads(data)), sort_keys=True).encode()
    if path.suffix == ".jsonl":
        rows = [_scrub(json.loads(line)) for line in data.splitlines() if line]
        return b"\n".join(json.dumps(row, sort_keys=True).encode() for row in rows)
    return data


def _published(root: Path) -> dict[str, bytes]:
    (run,) = (root / "runs").iterdir()
    run_id = json.loads((run / "config.json").read_bytes())["run_id"].encode()
    found: dict[str, bytes] = {}
    for part, base in (("run", run), ("vault", root / "vault"), ("corpus", root / "corpus")):
        for path in sorted(base.rglob("*")):
            if path.is_file() and not path.is_symlink():
                name = path.relative_to(base).as_posix().replace(run_id.decode(), "<run-id>")
                found[f"{part}/{name}"] = _bytes(path, run_id)
    return found


def test_a_mount_that_moves_the_data_root_publishes_the_same_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(_DATA_DIR, str(tmp_path / "library-data"))
    scan = write_scan(tmp_path / "source" / "scan.pdf")
    standalone = _published(_publish(scan, tmp_path / "standalone", None))
    consumer_root = tmp_path / "consumer-data"
    mounted = _published(_publish(scan, tmp_path / "mounted", consumer_root))
    assert os.environ[_DATA_DIR] == str(consumer_root)
    assert standalone.keys() == mounted.keys()
    assert [name for name in standalone if standalone[name] != mounted[name]] == []
    corpus = [name for name in mounted if name.startswith("corpus/") and name.endswith(".md")]
    assert corpus and any(MARKER_PREFIX.encode() in mounted[name] for name in corpus)
