"""A candidate's own model server: started once, reached by every page, stopped with its children.

The fake servers are short Python scripts on the loopback interface, so the lifecycle runs for
real -- process group, health polling, shutdown -- without a model or a GPU.
"""

import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from book_ocr.recovery.evaluation.survey.candidates.catalog import (
    CANDIDATES,
    ENVS,
    LocalServer,
    VllmServer,
)
from book_ocr.recovery.evaluation.survey.candidates.docling import MINERU_LLAMA_FALLBACK
from book_ocr.recovery.evaluation.survey.servers import local as local_server
from book_ocr.recovery.evaluation.survey.servers import vllm as vllm_server
from book_ocr.recovery.evaluation.survey.servers.vllm import ServerError
from book_ocr.recovery.evaluation.survey.smoke import run as smoke
from book_ocr.recovery.recognition.engines import candidate, launch
from book_ocr.recovery.recognition.engines.candidate import AdapterSpec, CandidateAdapter
from book_ocr.recovery.recognition.engines.protocol import EngineRejected, EngineRequest
from book_ocr.recovery.recognition.engines.shortlist import shortlist_adapters

_ENGINE = "mineru-standard-cuda"
# mineru-vl-utils' logits processor refuses vLLM 0.31 and later.
_VLLM_CEILING = (0, 31)

_SERVER = """
import http.server, json, os, subprocess, sys, time
port, record, delay, code = int(sys.argv[1]), sys.argv[2], float(sys.argv[3]), sys.argv[4]
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
with open(record, "w") as out:
    json.dump({"pid": os.getpid(), "child": child.pid, "seen": os.environ.get("SEEN")}, out)
if code != "serve":
    sys.exit(int(code))
time.sleep(delay)

class Health(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()

    def log_message(self, *args):
        pass

http.server.HTTPServer(("127.0.0.1", port), Health).serve_forever()
"""


def _server(tmp_path: Path, *, delay: float = 0.0, code: str = "serve", timeout: float = 30.0):
    script = tmp_path / "server.py"
    script.write_text(_SERVER, encoding="utf-8")
    record = tmp_path / "record.json"
    argv = ("{python}", "-I", str(script), "{port}", str(record), str(delay), code)
    spec = LocalServer(argv, env=(("SEEN", "{port}"),), load_timeout_s=timeout)
    return spec, record, {"python": sys.executable, "bin": str(Path(sys.executable).parent)}


def _gone(pid: int) -> bool:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        # A stopped child stays a zombie until its parent reaps it; that is not running.
        try:
            state = Path(f"/proc/{pid}/stat").read_text().split()[2]
        except OSError:  # it vanished between the two checks
            return True
        if state == "Z":
            return True
        time.sleep(0.1)
    return False


def test_a_local_server_serves_on_the_loopback_and_stops_with_its_children(tmp_path) -> None:
    spec, record, values = _server(tmp_path, delay=0.5)
    log = tmp_path / "logs" / "server.log"
    with local_server.running_server(spec, "test", tmp_path, log, values) as base:
        assert base.startswith("http://127.0.0.1:")
        assert httpx.get(f"{base}/health", timeout=5).status_code == 200
        started = json.loads(record.read_text())
        assert started["seen"] == base.rsplit(":", 1)[1]  # env takes the same placeholders
    assert _gone(started["pid"]) and _gone(started["child"])
    assert log.is_file()


def test_a_server_that_exits_during_startup_is_refused(tmp_path) -> None:
    spec, record, values = _server(tmp_path, code="3")
    with (
        pytest.raises(ServerError, match="exited with code 3"),
        local_server.running_server(spec, "test", tmp_path, tmp_path / "log", values),
    ):
        pass
    assert _gone(json.loads(record.read_text())["child"])


def test_a_server_never_healthy_is_refused_and_stopped(tmp_path) -> None:
    spec, record, values = _server(tmp_path, delay=600, timeout=1.0)
    with (
        pytest.raises(ServerError, match="not healthy"),
        local_server.running_server(spec, "test", tmp_path, tmp_path / "log", values),
    ):
        pass
    started = json.loads(record.read_text())
    assert _gone(started["pid"]) and _gone(started["child"])


def test_a_docker_served_candidate_keeps_its_container_lifecycle(tmp_path, monkeypatch) -> None:
    calls = []

    @contextmanager
    def container(server, label, data_dir, log_path):
        calls.append((server.model, label))
        yield "http://127.0.0.1:1"

    monkeypatch.setattr(vllm_server, "running_server", container)
    with local_server.running_server(VllmServer("m"), "x", tmp_path, tmp_path / "l", {}) as base:
        assert base == "http://127.0.0.1:1"
    assert calls == [("m", "x")]


def test_the_cuda_mineru_engine_reads_through_one_local_vllm_server(monkeypatch) -> None:
    declared = next(item for item in CANDIDATES if item.id == _ENGINE)
    assert declared.smoke is not None and isinstance(declared.smoke.server, LocalServer)
    server = declared.smoke.server
    assert "{port}" in server.argv and "127.0.0.1" in server.argv
    assert dict(server.env)["MINERU_MODEL_VLM_ENGINE"] == "vllm"
    page_env = dict(declared.smoke.env)
    assert page_env["MINERU_MODEL_VLM_SERVER_URL"] == "{server}"
    assert page_env["MINERU_DEVICE_MODE"] == "cuda"
    assert declared.smoke.fail_on == MINERU_LLAMA_FALLBACK
    pins = dict(item.split("==") for item in ENVS[declared.env].requirements)
    assert tuple(int(part) for part in pins["vllm"].split(".")[:2]) < _VLLM_CEILING
    (adapter,) = [item for item in shortlist_adapters() if item.engine_id == _ENGINE]
    assert adapter.gpu
    # Its availability does not ask Docker: the server comes from the candidate's environment.
    monkeypatch.setattr(vllm_server, "docker_problem", lambda image: "docker was asked")
    assert smoke._smoke_problem(declared, declared.smoke) is None


@pytest.mark.parametrize("stall", [False, True])
def test_a_batch_shares_its_server_until_a_page_times_out(tmp_path, monkeypatch, stall) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    adapter = CandidateAdapter(AdapterSpec(_ENGINE, "raw-json", ("{bin}/mineru-kit", "{out}")))
    monkeypatch.setattr(candidate, "require_available", lambda *_: {"bin": "/env/bin"})
    monkeypatch.setattr(launch, "require_available", lambda *_: {"bin": "/env/bin"})
    opened = []
    closed = []

    @contextmanager
    def one_server(server, label, data_dir, log_path, values):
        assert isinstance(server, LocalServer) and values["bin"] == "/env/bin"
        address = f"http://127.0.0.1:{4321 + len(opened)}"
        opened.append(address)
        try:
            yield address
        finally:
            closed.append(address)

    seen = []

    def run(argv, **kwargs):
        seen.append(kwargs["env"]["MINERU_MODEL_VLM_SERVER_URL"])
        if stall and len(seen) == 2:
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        row = {"x0": 1, "y0": 2, "x1": 90, "y1": 50, "text": "Read", "confidence": None}
        (Path(kwargs["cwd"]) / "raw_blocks.json").write_text(json.dumps({"blocks": [row]}))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(candidate, "running_server", one_server)
    monkeypatch.setattr(launch.subprocess, "run", run)
    adapter._candidate = replace(adapter._candidate, route="venv")
    adapter.open()
    for index in range(3):
        work = tmp_path / f"p{index}"
        work.mkdir()
        page = EngineRequest(work / "a.png", work / "a.pdf", work, "original", None, 100, 200)
        if stall and index == 1:
            with pytest.raises(EngineRejected, match="timed out"):
                adapter.read(page, "layout")
            assert closed == opened
        assert adapter.read(page, "layout").blocks[0].text == "Read"
    adapter.close()
    assert closed == opened
    assert len(opened) == (2 if stall else 1)
    assert seen == ([opened[0]] * 2 + [opened[1]] * 2 if stall else opened * 3)
