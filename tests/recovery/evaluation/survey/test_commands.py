"""The survey commands are usable in a wheel without checkout tooling or a GPU."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.recovery.evaluation.survey import envs


def _invoke(*args):
    return CliRunner().invoke(book_app, ["survey", *(str(arg) for arg in args)])


def test_survey_cli_install_uses_isolated_interpreter(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("UV_CACHE_DIR", str(tmp_path / "uv-cache"))
    monkeypatch.setattr(envs.shutil, "which", lambda command: command)
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        assert kwargs["env"]["UV_CACHE_DIR"] == str(tmp_path / "uv-cache")
        if argv[1] == "venv":
            (Path(argv[-1]) / "bin").mkdir(parents=True)
            (Path(argv[-1]) / "bin" / "python").touch()
        return subprocess.CompletedProcess(argv, 0, stdout="pkg==1\n")

    monkeypatch.setattr(envs.subprocess, "run", run)
    result = _invoke("install", "--envs", "paddle-fw,missing")
    assert result.exit_code == 1 and "unknown survey environment" in result.output
    installed = envs.installed_env(tmp_path, "paddle-fw")
    assert installed is not None and installed.freeze.read_text() == "pkg==1\n"
    assert installed.freeze.name == "book-ocr-freeze.txt"
    assert calls[0][:3] == ["uv", "venv", "--allow-existing"]
    assert calls[1][:5] == ["uv", "pip", "install", "--python", str(installed.python)]
    assert "--exclude-newer-package" in calls[1] and "--find-links" in calls[1]
    assert "--index" not in calls[1]
    assert calls[2] == ["uv", "pip", "freeze", "--python", str(installed.python)]


def test_survey_smoke_and_rescore_from_installed_command(tmp_path, scan_pdf, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    listed = _invoke("list", "--stage", "preprocess")
    assert "opencv" in listed.output and "tesseract" not in listed.output
    assert _invoke("smoke", "--candidates", "missing").exit_code == 2
    assert _invoke("smoke", "--candidates", "rapidocr", "--page", "bad").exit_code == 2
    out = tmp_path / "out"
    run = _invoke(
        "smoke",
        "--candidates",
        "rapidocr",
        "--out-dir",
        out,
        "--page",
        "synthetic",
        "--page",
        f"{scan_pdf}:1",
    )
    assert run.exit_code == 0, run.output
    assert (
        "book-ocr survey install --envs light" in next(out.glob("*/survey/survey.md")).read_text()
    )
    summary = next(out.glob("*/survey"))
    result = _invoke("rescore", summary)
    assert result.exit_code == 0 and "rescored 0" in result.output


def test_install_reports_subprocess_and_uv_errors(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(envs.shutil, "which", lambda _: None)
    assert "uv not found" in _invoke("install", "--envs", "light").output
    monkeypatch.setattr(envs.shutil, "which", lambda command: command)
    monkeypatch.setattr(envs.subprocess, "run", lambda *_a, **_k: SimpleNamespace(returncode=1))
    result = _invoke("install", "--envs", "light")
    assert result.exit_code == 1 and "command failed (1)" in result.output


def test_a_vendor_index_supplies_only_the_packages_it_is_named_for() -> None:
    """Regression: as a full index, the PyTorch and PaddlePaddle mirrors of Pillow, SymPy, and
    NumPy drew a `missing an upload date` warning per file and could outrank PyPI."""
    for name in ("pdf-docling", "pdf-unstructured", "paddle-fw"):
        spec = envs.ENVS[name]
        argv = envs.install_command(spec, Path("/env/bin/python"))
        assert spec.index and spec.undated
        assert "--index" not in argv and "--index-strategy" not in argv
        pages = [argv[i + 1] for i, flag in enumerate(argv) if flag == "--find-links"]
        assert pages == [envs.vendor_page(spec.index, package) for package in spec.undated]
        assert all(page.startswith(spec.index.rstrip("/") + "/") for page in pages)
        exempt = [argv[i + 1] for i, flag in enumerate(argv) if flag == "--exclude-newer-package"]
        assert exempt == [f"{package}=false" for package in spec.undated]
        assert argv[argv.index("--exclude-newer") + 1] == envs.EXCLUDE_NEWER
    assert envs.vendor_page("https://example.test/simple/", "torch") == (
        "https://example.test/simple/torch/"
    )
    with pytest.raises(ValueError, match="must name the packages"):
        envs.EnvSpec("bad", ("x==1",), index="https://example.test/simple/")
