"""Adapter dispatch and output validation at the host/isolated engine boundary."""

import json
import subprocess
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from book_ocr.recovery.evaluation.survey.candidates.catalog import CANDIDATES
from book_ocr.recovery.evaluation.survey.servers.vllm import ServerError
from book_ocr.recovery.recognition.engines import candidate, launch
from book_ocr.recovery.recognition.engines.candidate import AdapterSpec, CandidateAdapter
from book_ocr.recovery.recognition.engines.parse.common import RAW_BLOCKS, parse_directory
from book_ocr.recovery.recognition.engines.protocol import (
    EngineRejected,
    EngineRequest,
    EngineUnavailable,
)


@pytest.fixture
def request_for_page(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    return EngineRequest(
        tmp_path / "scan.png",
        tmp_path / "source.pdf",
        tmp_path,
        "original",
        None,
        100,
        200,
        "eng",
    )


@pytest.mark.parametrize("mode", ["output", "none", "exit", "fallback", "timeout"])
def test_process_adapter_checks_results_even_after_exit(
    request_for_page, monkeypatch, mode
) -> None:
    data = request_for_page.work_dir / "data"
    interpreter = data / "venvs/book-light/bin/python"
    interpreter.parent.mkdir(parents=True)
    interpreter.touch()
    adapter = CandidateAdapter(AdapterSpec("rapidocr", "raw-json", ("{python}", "{out}")))
    if mode == "fallback":
        adapter._candidate = replace(
            adapter._candidate, smoke=replace(adapter._candidate.smoke, fail_on="fallback")
        )

    def run(argv, **kwargs):
        assert argv == [str(interpreter), str(request_for_page.work_dir)]
        assert "VIRTUAL_ENV" not in kwargs["env"]
        if mode == "timeout":
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        if mode in {"output", "fallback"}:
            rows = [
                None,
                {"x0": 1, "y0": 2, "x1": 90, "y1": 50, "text": "Read", "confidence": 0.9},
                {"x0": 0, "y0": 50, "x1": 90, "y1": 99, "formula": {}, "confidence": True},
            ]
            (request_for_page.work_dir / RAW_BLOCKS).write_text(json.dumps({"blocks": rows}))
        log = "fallback" if mode == "fallback" else "\x1b[31mpage processed\x1b[0m\n"
        kwargs["stdout"].write(log)
        return SimpleNamespace(returncode=0 if mode == "none" else 1)

    monkeypatch.setattr(launch.subprocess, "run", run)
    if mode == "output":
        read = adapter.read(replace(request_for_page, model="override"), "ocr")
        assert read.blocks[0].text == "Read" and read.blocks[0].confidence == 0.9
        assert read.blocks[1].confidence is None and read.model == "override"
        return
    expected = {
        "none": "exited 0",
        "exit": "exit 1",
        "fallback": "silent fallback",
        "timeout": "timed out",
    }
    with pytest.raises(EngineRejected, match=expected[mode]) as error:
        adapter.read(request_for_page, "ocr")
    assert "\x1b" not in str(error.value)


def test_served_adapter_opens_once_and_closes_on_rejection(request_for_page, monkeypatch) -> None:
    events = []
    adapter = CandidateAdapter(AdapterSpec("dots-ocr", "markdown"))
    monkeypatch.setattr(candidate, "require_available", lambda *_: {})

    @contextmanager
    def run_server(spec, label, _data_dir, _log_path, _values):
        assert spec.model and label.endswith("dots-ocr")
        events.append("open")
        try:
            yield "http://localhost"
        finally:
            events.append("close")

    def chat(base, model, prompt, image, timeout, max_side):
        assert base == "http://localhost" and model and prompt and timeout > 0
        assert image == request_for_page.image and max_side is None
        return "A planted reading."

    monkeypatch.setattr(candidate, "running_server", run_server)
    monkeypatch.setattr(launch, "chat_content", chat)
    adapter.open()
    adapter.open()
    assert adapter.read(request_for_page, "ocr").blocks[0].text == "A planted reading."
    assert events == ["open"]
    adapter.close()

    def rejected(*_):
        raise ServerError("stopped answering")

    monkeypatch.setattr(launch, "chat_content", rejected)
    with pytest.raises(EngineRejected, match="stopped answering"):
        adapter.read(request_for_page, "ocr")
    assert events == ["open", "close", "open", "close"]

    monkeypatch.setattr(candidate, "running_server", rejected)
    with pytest.raises(EngineRejected, match="stopped answering"):
        adapter.open()


def test_ollama_adapter_checks_empty_and_failed_readings(request_for_page, monkeypatch) -> None:
    monkeypatch.setattr(launch, "_availability", lambda *_: (None, {}))
    adapter = CandidateAdapter(AdapterSpec("ollama-glm-ocr-latest", "markdown"))
    monkeypatch.setattr(
        launch, "read_page", lambda *_: SimpleNamespace(error=None, text="Planted.")
    )
    result = adapter.read(request_for_page, "ocr")
    assert result.model == "glm-ocr:latest" and result.blocks[0].text == "Planted."
    monkeypatch.setattr(launch, "read_page", lambda *_: SimpleNamespace(error=None, text=" "))
    with pytest.raises(EngineRejected, match="empty response"):
        adapter.read(request_for_page, "ocr")
    with pytest.raises(EngineUnavailable, match="not a surveyed candidate"):
        CandidateAdapter(AdapterSpec("unknown", "markdown"))
    blocked = next(item for item in CANDIDATES if item.smoke is None)
    with pytest.raises(EngineRejected, match="no model or prompt"):
        launch.read_ollama(blocked, request_for_page.image)


def test_mineru_content_list_then_markdown_fallback(tmp_path: Path) -> None:
    raw = tmp_path / "page_content_list.json"
    adjacent = tmp_path / "page.md"
    adjacent.write_text("Fallback paragraph.")
    rows = [
        {},
        {"type": "inline_equation", "bbox": [1, 2, 3, 4], "latex": "x=2"},
        {
            "type": "table",
            "bbox": [2, 3, 4, 5],
            "table_body": "| Name |\n| --- |\n| Gauge |",
            "table_caption": ["", "Table 3"],
        },
        {"type": "text", "bbox": [3, 4, 5, 6], "text": "Measured."},
    ]
    raw.write_text(json.dumps(rows))
    result = parse_directory("files", tmp_path, 200, 300)
    assert [item.kind for item in result] == ["inline-formula", "table", "text"]
    assert result[0].formula is not None and not result[0].formula.display
    assert result[1].table is not None and result[1].table.caption == "Table 3"
    raw.write_text("{")
    assert parse_directory("files", tmp_path, 200, 300)[0].text == "Fallback paragraph."


def test_middle_json_expands_nested_items_and_preserves_formula_spans(tmp_path: Path) -> None:
    from book_ocr.recovery.recognition.engines.parse.middle import parse_middle_file

    path = tmp_path / "middle.json"
    assert parse_middle_file(path, 100, 200) == []
    for bad in ("[]", '{"pages":[false]}', '{"pages":[{"blocks":null}]}'):
        path.write_text(bad)
        assert parse_middle_file(path, 100, 200) == []
    box = [0.1, 0.2, 0.9, 0.4]
    contents = [
        None,
        {"type": "text", "bbox": ["oops", 0, 2, 2], "content": ""},
        {"type": "text", "bbox": [2, 2, 1, 1]},
        {"type": "text", "bbox": [1, 2, 3]},
        {
            "type": "list",
            "content": [
                {
                    "type": "text",
                    "bbox": box,
                    "content": [
                        {"type": "text", "content": "Value "},
                        {"type": "equation_inline", "content": "x=2"},
                        {"type": "text", "content": ""},
                    ],
                },
                {"type": "equation", "bbox": [3, 6, 10, 11], "content": "y=3"},
            ],
        },
        {
            "type": "image",
            "content": [
                False,
                {"type": "image_body", "content": "non-reading"},
                {"type": "image_caption", "bbox": box, "content": " "},
                {
                    "type": "image_caption",
                    "bbox": box,
                    "content": ["Figure 4", {"content": "Gauge"}],
                },
            ],
        },
    ]
    path.write_text(json.dumps({"schema": "middle", "pages": [{"blocks": contents}]}))
    reading = parse_middle_file(path, 100, 200)
    assert [(row.order, row.kind, row.text) for row in reading] == [
        (0, "body", "Value $x=2$"),
        (1, "formula", "y=3"),
        (2, "caption", "Figure 4\nGauge"),
    ]
    assert reading[0].x0 == 10 and reading[0].y0 == 40
    assert reading[1].x0 == 3 and reading[1].formula.latex == "y=3"
