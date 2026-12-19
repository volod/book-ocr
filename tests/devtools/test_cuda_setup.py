"""Host probes use the selected interpreter and never choose a fallback on failure."""

import subprocess
import sysconfig

import pytest

from book_ocr.devtools import cuda_setup


def test_headers_are_compiled_with_engine_include(monkeypatch):
    calls = []
    monkeypatch.setattr(cuda_setup, "_command", lambda args, source: calls.append((args, source)))
    cuda_setup._headers()
    ((args, source),) = calls
    assert sysconfig.get_path("include") in args
    assert "Python.h" in source


@pytest.mark.parametrize("setting", [None, "0", "1"])
def test_sampler_requires_explicit_native_selection(monkeypatch, setting):
    monkeypatch.delenv("VLLM_USE_FLASHINFER_SAMPLER", raising=False)
    if setting is not None:
        monkeypatch.setenv("VLLM_USE_FLASHINFER_SAMPLER", setting)
    probes = [probe for _, probe in cuda_setup.checks()]
    assert cuda_setup._attention in probes
    assert (cuda_setup._native in probes) == (setting == "0")
    assert (cuda_setup._flashinfer in probes) == (setting != "0")


def test_missing_dependencies_are_reported_together(monkeypatch, caplog):
    def missing():
        raise FileNotFoundError("ninja")

    def compile_error():
        raise subprocess.CalledProcessError(1, ["gcc"])

    monkeypatch.setattr(
        cuda_setup, "checks", lambda: [("Python.h", compile_error), ("Ninja", missing)]
    )
    assert cuda_setup.main() == 1
    assert "FAILED Python.h" in caplog.text
    assert "FAILED Ninja" in caplog.text
