"""Host GPU and RAM detection with stdlib tools only (`nvidia-smi`, `/proc/meminfo`).

Parsing is split from the subprocess call so it is testable without a GPU, and every probe
returns an empty or zero reading on a host that cannot answer.
"""

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

_SMI_QUERY = "name,memory.total,memory.free,driver_version"
_NVIDIA_SMI_CANDIDATES = ("nvidia-smi", "/usr/bin/nvidia-smi", "/usr/local/bin/nvidia-smi")
_SMI_TIMEOUT_S = 15
_SMI_FIELDS = 4
_KIB_PER_MIB = 1024


@dataclass
class Gpu:
    index: int
    name: str
    total_mb: int
    free_mb: int
    driver: str


def parse_smi(stdout: str) -> list[Gpu]:
    """Parse `nvidia-smi --query-gpu=... --format=csv,noheader,nounits` output."""
    gpus: list[Gpu] = []
    for i, line in enumerate(stdout.strip().splitlines()):
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < _SMI_FIELDS:
            continue
        name, total, free, driver = parts[:_SMI_FIELDS]
        try:
            gpus.append(Gpu(i, name, int(float(total)), int(float(free)), driver))
        except ValueError:
            continue
    return gpus


def _nvidia_smi_candidates() -> list[str]:
    """Executable candidates for nvidia-smi, de-duplicated in preference order."""
    candidates: list[str] = []
    resolved = shutil.which("nvidia-smi")
    if resolved is not None:
        candidates.append(resolved)
    candidates.extend(_NVIDIA_SMI_CANDIDATES)
    return list(dict.fromkeys(candidates))


def detect_gpus() -> list[Gpu]:
    """Detect host GPUs via nvidia-smi. Returns [] when none or no driver."""
    for executable in _nvidia_smi_candidates():
        try:
            out = subprocess.run(
                [executable, f"--query-gpu={_SMI_QUERY}", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=_SMI_TIMEOUT_S,
                check=False,
            )
        except (FileNotFoundError, subprocess.SubprocessError):
            continue
        if out.returncode != 0:
            continue
        gpus = parse_smi(out.stdout)
        if gpus:
            return gpus
    return []


def max_vram_mb(gpus: list[Gpu]) -> int:
    """Largest single-GPU total VRAM in MB."""
    return max((g.total_mb for g in gpus), default=0)


def parse_meminfo(text: str) -> int:
    """Total system RAM in MB from /proc/meminfo contents (MemTotal is in kB)."""
    for line in text.splitlines():
        if line.startswith("MemTotal:"):
            try:
                return int(line.split()[1]) // _KIB_PER_MIB
            except (IndexError, ValueError):
                return 0
    return 0


def detect_ram_mb() -> int:
    """Total host RAM in MB (Linux /proc/meminfo). Returns 0 if unavailable."""
    try:
        return parse_meminfo(Path("/proc/meminfo").read_text(encoding="utf-8"))
    except OSError:
        return 0
