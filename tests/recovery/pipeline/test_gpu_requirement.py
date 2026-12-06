"""A run that needs the GPU fails loudly instead of reading on the CPU.

Development hosts have an NVIDIA GPU. A GPU engine is refused before the run when the driver
cannot report a GPU, the run stops before a batch when the GPU became unusable, and it stops
after an engine call that held no GPU memory. Committed stages survive and resume continues.
"""

import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.runner import BookRunError, resume_run, start_run
from book_ocr.recovery.recognition.engines import candidate, launch
from book_ocr.recovery.recognition.engines.candidate import AdapterSpec, CandidateAdapter
from book_ocr.recovery.recognition.engines.fake import FakeEngine
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.recognition.engines.shortlist import CPU_ENGINES, shortlist_adapters
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.recognize import recognition_stages
from book_ocr.recovery.stages.render import RenderStage
from book_ocr.support import gpu
from book_ocr.support.hardware import Gpu

_HEALTHY = gpu.GpuProbe((Gpu(0, "Test GPU", 8151, 7600, "595.99"),), None)
_DRIVER = "NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver."


class _GpuEngine(FakeEngine):
    """The fake engine, declared as a GPU engine; `fallback_on` pages read on the CPU."""

    engine_id = "gpu-fake"
    gpu = True

    def __init__(self, fallback_on: set[int] | None = None) -> None:
        self.fallback_on = fallback_on or set()
        self.pages: list[str] = []

    def read(self, request: EngineRequest, stage: str) -> EngineRead:
        page = request.work_dir.parent.name
        self.pages.append(page)
        if int(page[1:]) in self.fallback_on:
            raise gpu.GpuRequirementError("engine gpu-fake ran without the GPU")
        read = super().read(request, stage)
        return EngineRead(self.engine_id, read.model, read.variant, stage, read.blocks)


def _registry(engine: object) -> StageRegistry:
    adapters = AdapterRegistry((engine,))  # type: ignore[arg-type]
    return StageRegistry((RenderStage(), *recognition_stages(adapters)))


def _request(scan_pdf: Path, engine: str, pages: str = "1-3") -> RunRequest:
    stages = (BookStageSpec(name="render"), BookStageSpec(name="ocr", params={"engine": engine}))
    return RunRequest(source=scan_pdf, pages=pages, batch_pages=1, stages=stages)


def _probes(monkeypatch: pytest.MonkeyPatch, *answers: gpu.GpuProbe) -> list[gpu.GpuProbe]:
    """Answer each probe in turn, repeating the last one."""
    queue = list(answers)

    def probe(runner: object = None) -> gpu.GpuProbe:
        return queue.pop(0) if len(queue) > 1 else queue[0]

    monkeypatch.setattr(gpu, "probe_gpus", probe)
    return queue


def _completed(code: int, out: str = "", err: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout=out, stderr=err)


def test_the_probe_names_what_is_wrong_with_the_gpu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gpu, "nvidia_smi_candidates", lambda: ["/a/nvidia-smi"])
    failed = gpu.probe_gpus(lambda args: _completed(9, out=_DRIVER))
    assert failed.problem == f"nvidia-smi failed with exit code 9: {_DRIVER}"
    assert gpu.probe_gpus(lambda args: _completed(0, out="\n")).problem == "nvidia-smi lists no GPU"
    healthy = gpu.probe_gpus(lambda args: _completed(0, out="RTX, 8151, 7600, 595.99\n"))
    assert healthy.problem is None and healthy.gpus[0].free_mb == 7600

    def missing(args: list[str]) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError(args[0])

    assert "not found" in str(gpu.probe_gpus(missing).problem)
    with pytest.raises(gpu.GpuRequirementError, match="7600 MB free; another process"):
        gpu.require_gpu(["engine x"], need_mb=8000, probe=lambda: _HEALTHY)
    # A budget above the device total is the VRAM check's refusal, not a busy GPU.
    assert gpu.require_gpu(["engine x"], need_mb=9000, probe=lambda: _HEALTHY) is _HEALTHY


def test_gpu_use_is_proved_by_the_engine_process_tree(monkeypatch: pytest.MonkeyPatch) -> None:
    parents = {41: 40, 40: 7, 99: 1}
    monkeypatch.setattr(gpu, "nvidia_smi_candidates", lambda: ["nvidia-smi"])
    assert gpu.descends_from(41, 7, parents.get) and not gpu.descends_from(99, 7, parents.get)

    def watch(apps: str, used: list[str]) -> gpu.GpuUseWatch:
        readings = iter(used)

        def runner(args: list[str]) -> subprocess.CompletedProcess[str]:
            if "--query-compute-apps=pid,used_memory" in args:
                return _completed(0, out=apps)
            return _completed(0, out=next(readings, used[-1]))

        found = gpu.GpuUseWatch(7, runner=runner, parent=parents.get)
        found.baseline_mb = gpu.device_used_mb(runner)
        found.poll()
        return found

    assert watch("41, 2781\n", ["30"]).used
    assert not watch("99, 2781\n", ["30", "3000"]).used  # another process held the GPU
    assert watch("", ["30", "300"]).used  # the driver lists no process; the device rose
    assert not watch("", ["30", "40"]).used


def test_every_shortlisted_engine_but_the_cpu_reader_needs_the_gpu() -> None:
    flags = {adapter.engine_id: adapter.gpu for adapter in shortlist_adapters()}
    assert {engine for engine, needs in flags.items() if not needs} == set(CPU_ENGINES)
    assert flags["mineru-standard"] and flags["docling"]


def test_a_gpu_run_is_refused_before_it_starts_on_a_broken_gpu(
    scan_pdf: Path, out_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _probes(monkeypatch, gpu.GpuProbe((), f"nvidia-smi failed with exit code 9: {_DRIVER}"))
    with pytest.raises(BookRunError, match="engine gpu-fake: requires a usable NVIDIA GPU"):
        start_run(_request(scan_pdf, "gpu-fake"), out_root, _registry(_GpuEngine()))
    assert not out_root.exists()
    # Another process holds the memory a declared budget needs.
    _probes(monkeypatch, gpu.GpuProbe((Gpu(0, "Test GPU", 8151, 1200, "595.99"),), None))
    params = {"engine": "gpu-fake", "vram_mb": {"gpu-fake": 3000}}
    stages = (BookStageSpec(name="render"), BookStageSpec(name="ocr", params=params))
    budget = replace(_request(scan_pdf, "gpu-fake"), stages=stages)
    with pytest.raises(BookRunError, match="1200 MB free; another process holds the GPU"):
        start_run(budget, out_root, _registry(_GpuEngine()))
    # A CPU engine never asks the GPU.
    outcome = start_run(_request(scan_pdf, "fake", "1"), out_root, _registry(FakeEngine()))
    assert outcome.outcomes["ran"] == 2


def test_a_gpu_lost_between_batches_stops_the_run_and_resume_continues(
    scan_pdf: Path, out_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = gpu.GpuProbe((), "nvidia-smi lists no GPU")
    # Preflight, batch 1, and batch 2 see the GPU; batch 3 does not.
    _probes(monkeypatch, _HEALTHY, _HEALTHY, _HEALTHY, broken)
    engine = _GpuEngine()
    with pytest.raises(gpu.GpuRequirementError, match="Committed stages are kept") as stopped:
        start_run(_request(scan_pdf, "gpu-fake"), out_root, _registry(engine))
    assert "lists no GPU" in str(stopped.value)
    assert engine.pages == ["p0001", "p0002"]
    run_dir = next(out_root.iterdir())
    _probes(monkeypatch, _HEALTHY)
    resume_run(run_dir, registry=_registry(engine))
    assert engine.pages == ["p0001", "p0002", "p0003"]


def test_an_engine_that_fell_back_to_the_cpu_stops_the_run(
    scan_pdf: Path, out_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _probes(monkeypatch, _HEALTHY)
    engine = _GpuEngine(fallback_on={2})
    with pytest.raises(gpu.GpuRequirementError, match="ran without the GPU"):
        start_run(_request(scan_pdf, "gpu-fake"), out_root, _registry(engine))
    run_dir = next(out_root.iterdir())
    assert (run_dir / "pages/p0001/ocr/stage.json").is_file()
    assert not (run_dir / "pages/p0002/ocr/stage.json").exists()  # not recorded as a failed page
    engine.fallback_on.clear()
    resume_run(run_dir, registry=_registry(engine))
    assert engine.pages == ["p0001", "p0002", "p0002", "p0003"]


def test_the_cli_exits_three_when_the_gpu_stops_a_run(
    scan_pdf: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import typer

    from book_ocr.cli.context import set_stage_registry

    _probes(monkeypatch, _HEALTHY)
    mounted = typer.Typer()

    @mounted.callback()
    def setup(ctx: typer.Context) -> None:
        set_stage_registry(ctx, _registry(_GpuEngine(fallback_on={1})))

    mounted.add_typer(book_app, name="book")
    config = tmp_path / "gpu.yaml"
    config.write_text("stages:\n  - render\n  - name: ocr\n    params: {engine: gpu-fake}\n")
    args = ["book", "run", str(scan_pdf), "--pages", "1-2", "--config", str(config)]
    result = CliRunner().invoke(mounted, [*args, "--out-dir", str(tmp_path / "runs")])
    assert result.exit_code == 3, result.output
    assert "ran without the GPU" in result.output


def test_a_process_engine_without_gpu_memory_stops_and_a_watched_call_reports_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    adapter = CandidateAdapter(AdapterSpec("mineru-standard", "files", gpu=True))
    request = EngineRequest(
        tmp_path / "p.png", tmp_path / "p.pdf", tmp_path, "original", None, 9, 9
    )
    monkeypatch.setattr(candidate, "require_available", lambda *args: {"bin": "", "python": ""})
    monkeypatch.setattr(candidate, "output_present", lambda *args: True)
    monkeypatch.setattr(candidate, "run_command", lambda *a, **k: launch.CommandOutcome(0, False))
    with pytest.raises(gpu.GpuRequirementError, match="mineru-standard ran without the GPU"):
        adapter._from_process(request)

    class _Watch:
        def __init__(self, pid: int) -> None:
            self.pid = pid
            self.used = pid > 0

        def __enter__(self) -> "_Watch":
            return self

        def __exit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr(launch, "GpuUseWatch", _Watch)
    monkeypatch.setattr(launch, "tool_environment", lambda data, bin_dir: {})
    command = (sys.executable, "-c", "print('read')")
    outcome = launch.run_command("e", command, {}, tmp_path, tmp_path, 30, (), None, watch_gpu=True)
    assert outcome == launch.CommandOutcome(0, True)
    assert "read" in (tmp_path / launch.LOG_NAME).read_text(encoding="utf-8")
