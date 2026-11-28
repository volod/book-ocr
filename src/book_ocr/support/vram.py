"""NVML readers for device-wide and per-process VRAM.

`pynvml` comes from the optional `telemetry` extra and is imported lazily; without it a reader
cannot be built and the caller records the reading as unavailable, never as zero.
"""

from collections.abc import Callable
from typing import Any

_BYTES_PER_MB = 1024 * 1024
_MISSING = "VRAM telemetry needs the [telemetry] extra: pip install 'book-ocr[telemetry]'"


class TelemetryUnavailable(RuntimeError):
    """NVML is not installed or not usable on this host."""


def _nvml() -> Any:
    try:
        import pynvml
    except ImportError as exc:
        raise TelemetryUnavailable(_MISSING) from exc
    pynvml.nvmlInit()
    return pynvml


def nvml_process_reader() -> Callable[[], dict[int, int]]:
    """A reader returning {pid: used VRAM MB} across GPUs, for PID attribution."""
    pynvml = _nvml()

    def read() -> dict[int, int]:
        usage: dict[int, int] = {}
        for i in range(pynvml.nvmlDeviceGetCount()):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            for proc in pynvml.nvmlDeviceGetComputeRunningProcesses(handle):
                mb = (proc.usedGpuMemory or 0) // _BYTES_PER_MB
                usage[proc.pid] = usage.get(proc.pid, 0) + mb
        return usage

    return read


def nvml_reader() -> Callable[[], int]:
    """A reader returning total used VRAM (MB) across GPUs."""
    pynvml = _nvml()

    def read() -> int:
        total = 0
        for i in range(pynvml.nvmlDeviceGetCount()):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            total += pynvml.nvmlDeviceGetMemoryInfo(handle).used
        return int(total // _BYTES_PER_MB)

    return read
