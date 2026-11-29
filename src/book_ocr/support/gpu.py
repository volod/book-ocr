"""Fail a GPU run loudly instead of letting an engine fall back to the CPU.

Every development host has an NVIDIA GPU. A GPU engine that quietly runs on the CPU produces a
slower reading recorded under the GPU profile's identity, so a run that needs the GPU stops
instead. Three checks enforce that: the host probe before the run, the same probe before each
batch, and the proof after each engine call that one of the engine's processes held GPU memory.
A stopped run keeps its committed stages; resume continues once the GPU is usable again.

Everything here shells out to `nvidia-smi`, so no CUDA library is imported, and every probe
takes an injectable runner so tests need no GPU.
"""

import subprocess
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import Self

from book_ocr.support.hardware import Gpu, nvidia_smi_candidates, parse_smi

type Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]

_QUERY_GPUS = ("--query-gpu=name,memory.total,memory.free,driver_version",)
_QUERY_APPS = ("--query-compute-apps=pid,used_memory",)
_QUERY_USED = ("--query-gpu=memory.used",)
_CSV = ("--format=csv,noheader,nounits",)
_TIMEOUT_S = 15
_SAMPLE_INTERVAL_S = 0.25
# Used only where the driver lists no process at all (some virtualised drivers): a call whose
# device memory rose by this much is taken as GPU use.
DEVICE_RISE_MB = 256
_PROC = Path("/proc")
_INIT_PID = 1


class GpuRequirementError(RuntimeError):
    """A run that needs an NVIDIA GPU cannot use one. The run stops and keeps committed work."""


@dataclass(frozen=True)
class GpuProbe:
    """What `nvidia-smi` reported, or why it could not report a usable GPU."""

    gpus: tuple[Gpu, ...]
    problem: str | None


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=_TIMEOUT_S, check=False)


def _smi(args: Sequence[str], runner: Runner | None) -> subprocess.CompletedProcess[str] | str:
    """The first `nvidia-smi` that runs, or the reason none did."""
    call = runner or _run
    for executable in nvidia_smi_candidates():
        try:
            return call([executable, *args])
        except FileNotFoundError:
            continue
        except subprocess.TimeoutExpired:
            return f"nvidia-smi did not answer within {_TIMEOUT_S} s"
    return "nvidia-smi was not found; install the NVIDIA driver"


def _first_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[0] if lines else "no message"


def probe_gpus(runner: Runner | None = None) -> GpuProbe:
    """The host's GPUs, or the reason a GPU engine cannot use one."""
    result = _smi((*_QUERY_GPUS, *_CSV), runner)
    if isinstance(result, str):
        return GpuProbe((), result)
    if result.returncode != 0:
        detail = _first_line(f"{result.stdout}\n{result.stderr}")
        return GpuProbe((), f"nvidia-smi failed with exit code {result.returncode}: {detail}")
    gpus = tuple(parse_smi(result.stdout))
    if not gpus:
        return GpuProbe((), "nvidia-smi lists no GPU")
    return GpuProbe(gpus, None)


def require_gpu(
    users: Sequence[str],
    *,
    need_mb: int | None = None,
    probe: Callable[[], GpuProbe] | None = None,
) -> GpuProbe:
    """The probe, or `GpuRequirementError` naming who needs the GPU and what is wrong."""
    found = (probe or probe_gpus)()
    names = ", ".join(sorted(set(users)))
    if found.problem is not None:
        raise GpuRequirementError(f"{names}: requires a usable NVIDIA GPU, but {found.problem}")
    free = max(gpu.free_mb for gpu in found.gpus)
    total = max(gpu.total_mb for gpu in found.gpus)
    # A budget above the device's total is the VRAM refusal's to report; here the device is
    # big enough and another process holds the memory the engine needs.
    if need_mb is not None and free < need_mb <= total:
        raise GpuRequirementError(
            f"{names}: requires {need_mb} MB of free VRAM, but the GPU has {free} MB free; "
            "another process holds the GPU"
        )
    return found


def declared_probe(total_mb: int | None) -> GpuProbe:
    """The probe a caller's declared host gives: one GPU of `total_mb`, or none."""
    if total_mb is None:
        return GpuProbe((), "the declared host has no CUDA device")
    return GpuProbe((Gpu(0, "declared host", total_mb, total_mb, ""),), None)


def compute_apps(runner: Runner | None = None) -> list[tuple[int, int]] | None:
    """`(pid, used MB)` for each process holding GPU memory, or None when the query fails."""
    result = _smi((*_QUERY_APPS, *_CSV), runner)
    if isinstance(result, str) or result.returncode != 0:
        return None
    apps: list[tuple[int, int]] = []
    for line in result.stdout.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < len(("pid", "used")):
            continue
        try:
            apps.append((int(parts[0]), int(float(parts[1]))))
        except ValueError:
            continue
    return apps


def device_used_mb(runner: Runner | None = None) -> int | None:
    """Used memory summed over every GPU, or None when the query fails."""
    result = _smi((*_QUERY_USED, *_CSV), runner)
    if isinstance(result, str) or result.returncode != 0:
        return None
    try:
        return sum(int(float(line)) for line in result.stdout.split() if line.strip())
    except ValueError:
        return None


def _parent(pid: int) -> int | None:
    """The parent PID from `/proc/<pid>/stat`, or None once the process is gone."""
    try:
        stat = (_PROC / str(pid) / "stat").read_text(encoding="ascii", errors="replace")
    except OSError:
        return None
    fields = stat.rsplit(")", 1)[-1].split()
    try:
        return int(fields[1])
    except (IndexError, ValueError):
        return None


def descends_from(pid: int, root: int, parent: Callable[[int], int | None] = _parent) -> bool:
    """True when `pid` is `root` or one of its descendants."""
    current: int | None = pid
    seen: set[int] = set()
    while current is not None and current not in seen:
        if current == root:
            return True
        if current <= _INIT_PID:
            return False
        seen.add(current)
        current = parent(current)
    return False


@dataclass
class GpuUseWatch:
    """Watch one engine process and its children for GPU memory while it runs."""

    root: int
    runner: Runner | None = None
    parent: Callable[[int], int | None] = _parent
    interval: float = _SAMPLE_INTERVAL_S
    held_mb: int = 0
    listed_any: bool = False
    baseline_mb: int | None = None
    peak_mb: int | None = None
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    @property
    def used(self) -> bool:
        """The engine held GPU memory, or the device rose where no process can be listed."""
        if self.held_mb > 0:
            return True
        if self.listed_any or self.baseline_mb is None or self.peak_mb is None:
            return False
        return self.peak_mb - self.baseline_mb >= DEVICE_RISE_MB

    def poll(self) -> None:
        apps = compute_apps(self.runner)
        if apps:
            self.listed_any = True
            for pid, used in apps:
                if used > 0 and descends_from(pid, self.root, self.parent):
                    self.held_mb = max(self.held_mb, used)
        if not self.listed_any:
            used_now = device_used_mb(self.runner)
            if used_now is not None:
                self.peak_mb = used_now if self.peak_mb is None else max(self.peak_mb, used_now)

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.poll()
            self._stop.wait(self.interval)

    def __enter__(self) -> Self:
        self.baseline_mb = device_used_mb(self.runner)
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=_TIMEOUT_S)
