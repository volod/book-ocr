"""CPU-only checks for optional host probes and model transport behavior."""

import json
import subprocess
import sys
import urllib.error
from io import BytesIO
from types import SimpleNamespace

import pytest

from book_ocr.cli.runtime import run_app
from book_ocr.recovery.correct.ollama import ModelRequestError, OllamaProposer
from book_ocr.recovery.correct.proposal import BlockPrompt
from book_ocr.support.hardware import detect_gpus, max_vram_mb, parse_meminfo
from book_ocr.support.vram import TelemetryUnavailable, nvml_process_reader, nvml_reader


@pytest.mark.parametrize(
    ("error", "code"), [(None, 0), (KeyboardInterrupt(), 130), (RuntimeError("fixture"), 1)]
)
def test_console_runtime_exit_codes(error, code, capsys) -> None:
    def command(**_kwargs):
        if error:
            raise error

    assert run_app(command, ["example"], "book-ocr") == code
    if error is not None:
        assert capsys.readouterr().err


def test_gpu_host_probe_falls_back_across_executables(monkeypatch) -> None:
    from book_ocr.support import hardware

    monkeypatch.setattr(hardware.shutil, "which", lambda _: "/first/nvidia-smi")
    calls = []

    def run(argv, **_kwargs):
        calls.append(argv[0])
        if len(calls) == 1:
            raise FileNotFoundError
        if len(calls) == 2:
            return subprocess.CompletedProcess(argv, 1, stdout="")
        return subprocess.CompletedProcess(
            argv, 0, stdout="bad\ndevice, bad, 0, 1\nSynthetic GPU, 12000, 7000, 123"
        )

    monkeypatch.setattr(hardware.subprocess, "run", run)
    (gpu,) = detect_gpus()
    assert gpu.index == 2 and gpu.free_mb == 7000 and max_vram_mb([gpu]) == 12000
    assert calls[0] == "/first/nvidia-smi"
    assert parse_meminfo("MemTotal: 2048 kB") == 2
    assert parse_meminfo("MemTotal: malformed") == parse_meminfo("") == 0


def test_nvml_readers_aggregate_gpus_with_an_optional_dependency(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "pynvml", None)
    with pytest.raises(TelemetryUnavailable, match="telemetry"):
        nvml_reader()
    calls = []
    mb = 1024**2
    stub = SimpleNamespace(
        nvmlInit=lambda: calls.append("init"),
        nvmlDeviceGetCount=lambda: 2,
        nvmlDeviceGetHandleByIndex=lambda index: index,
        nvmlDeviceGetMemoryInfo=lambda gpu: SimpleNamespace(used=(gpu + 5) * mb),
        nvmlDeviceGetComputeRunningProcesses=lambda gpu: [
            SimpleNamespace(pid=1, usedGpuMemory=(gpu + 1) * mb),
            SimpleNamespace(pid=2, usedGpuMemory=None),
        ],
    )
    monkeypatch.setitem(sys.modules, "pynvml", stub)
    assert nvml_reader()() == 11
    assert nvml_process_reader()() == {1: 3, 2: 0}
    assert calls == ["init", "init"]


def test_ollama_proposer_transports_crop_and_unloads_after_use(monkeypatch) -> None:
    calls = []

    def urlopen(request, *, timeout):
        assert request.full_url == "http://localhost:11434/api/chat" and timeout
        payload = json.loads(request.data)
        calls.append(payload)
        if "keep_alive" in payload:
            raise urllib.error.URLError("gone")
        content = '{"edits":[]}' if len(calls) == 1 else "unstructured"
        return BytesIO(json.dumps({"message": {"content": content}}).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)
    proposer = OllamaProposer("planted", "http://localhost:11434")
    proposer.unload()
    assert not calls
    prompt = BlockPrompt("p1", "b1", "Planted text", "", "", "", "", b"crop")
    assert not proposer.propose(prompt).unparsed
    assert proposer.propose(prompt).unparsed
    (message,) = calls[0]["messages"]
    assert message["images"] == ["Y3JvcA=="] and "Planted text" in message["content"]
    proposer.unload()
    assert calls[-1]["keep_alive"] == 0

    def timeout(*_args, **_kwargs):
        raise TimeoutError

    monkeypatch.setattr("urllib.request.urlopen", timeout)
    with pytest.raises(ModelRequestError, match="TimeoutError"):
        proposer.propose(prompt)
