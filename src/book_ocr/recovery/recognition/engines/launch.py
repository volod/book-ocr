"""Run a surveyed engine in its own environment, or read a page from a server it needs.

Nothing here imports an engine library into this process. A missing environment, binary, or
daemon is `EngineUnavailable`. A run that exits badly and writes nothing, or that silently falls
back to a weaker mode, is `EngineRejected` -- a segfault after a complete output file is not.
"""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from book_ocr.recovery.evaluation.survey.candidates.catalog import Candidate
from book_ocr.recovery.evaluation.survey.envs import tool_environment
from book_ocr.recovery.evaluation.survey.servers.ollama import read_page
from book_ocr.recovery.evaluation.survey.servers.vllm import ServerError, chat_content
from book_ocr.recovery.evaluation.survey.smoke.run import _availability
from book_ocr.recovery.recognition.engines.protocol import (
    EngineRejected,
    EngineTimeout,
    EngineUnavailable,
)
from book_ocr.recovery.recognition.engines.runners import RUNNERS_DIR
from book_ocr.support.gpu import GpuRequirementError, GpuUseWatch

LOG_NAME = "engine.log"
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def require_available(candidate: Candidate, data_dir: Path) -> dict[str, str]:
    """Placeholder values for the engine's command, or a named refusal when it cannot run."""
    problem, values = _availability(candidate, data_dir)
    resolved = dict(values)
    resolved["runners"] = str(RUNNERS_DIR)
    if problem:
        raise EngineUnavailable(candidate.id, problem)
    return resolved


@dataclass(frozen=True)
class CommandOutcome:
    """The engine's exit code and, when it was watched, whether it held GPU memory."""

    returncode: int
    gpu_used: bool | None = None


def run_command(
    engine: str,
    argv: tuple[str, ...],
    values: dict[str, str],
    work_dir: Path,
    data_dir: Path,
    timeout_s: float,
    extra_env: tuple[tuple[str, str], ...],
    fail_on: str | None,
    *,
    watch_gpu: bool = False,
) -> CommandOutcome:
    """Run the engine and report its exit code; a timeout or a logged fallback is refused."""
    command = [part.format(**values) for part in argv]
    bin_dir = Path(values["bin"]) if values.get("bin") else None
    env = tool_environment(data_dir, bin_dir)
    env.update({key: template.format(**values) for key, template in extra_env})
    log_path = work_dir / LOG_NAME
    with log_path.open("w", encoding="utf-8") as log:
        if watch_gpu:
            returncode, used = _run_watched(engine, command, work_dir, env, log, timeout_s)
        else:
            try:
                completed = subprocess.run(
                    command,
                    cwd=work_dir,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=timeout_s,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                raise EngineTimeout(engine, f"timed out after {timeout_s:.0f}s") from None
            returncode, used = completed.returncode, None
    _refuse_fallback(engine, log_path, fail_on)
    return CommandOutcome(returncode, used)


def _run_watched(
    engine: str,
    command: list[str],
    work_dir: Path,
    env: dict[str, str],
    log: TextIO,
    timeout_s: float,
) -> tuple[int, bool]:
    """Run the engine while watching its process tree for GPU memory."""
    process = subprocess.Popen(command, cwd=work_dir, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        with GpuUseWatch(process.pid) as watch:
            try:
                returncode = process.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                raise EngineTimeout(engine, f"timed out after {timeout_s:.0f}s") from None
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    return returncode, watch.used


def read_served(candidate: Candidate, base: str, image: Path) -> str:
    """One chat request against a server this process already started."""
    smoke = candidate.smoke
    if smoke is None or not smoke.model or not smoke.prompt:
        raise EngineRejected(candidate.id, "served engine has no model or prompt")
    try:
        return chat_content(
            base, smoke.model, smoke.prompt, image, smoke.timeout_s, smoke.max_image_side
        )
    except ServerError as exc:
        raise EngineRejected(candidate.id, str(exc)) from None


def read_ollama(candidate: Candidate, image: Path, *, require_gpu: bool = False) -> str:
    """One Ollama page read. An empty or failed reading is a rejection, not a blank page.

    With `require_gpu`, a model Ollama placed without any VRAM stops the run: it read on the CPU.
    """
    smoke = candidate.smoke
    if smoke is None or not smoke.model or not smoke.prompt:
        raise EngineRejected(candidate.id, "ollama engine has no model or prompt")
    reading = read_page(smoke.model, smoke.prompt, image, smoke.timeout_s, None)
    if reading.error or not reading.text.strip():
        raise EngineRejected(candidate.id, reading.error or "empty response")
    if require_gpu and not (reading.vram_resident_mb or 0) > 0:
        raise GpuRequirementError(
            f"engine {candidate.id} ran without the GPU: Ollama placed {smoke.model} with no VRAM"
        )
    return reading.text


def log_tail(work_dir: Path, limit: int = 400) -> str:
    """The last part of an engine log, with terminal color codes removed."""
    path = work_dir / LOG_NAME
    if not path.is_file():
        return ""
    text = _ANSI.sub("", path.read_text(encoding="utf-8", errors="replace"))
    compact = " ".join(line.strip() for line in text.splitlines() if line.strip())
    return compact[-limit:]


def _refuse_fallback(engine: str, log_path: Path, fail_on: str | None) -> None:
    if not fail_on or not log_path.is_file():
        return
    log = log_path.read_text(encoding="utf-8", errors="replace")
    if fail_on in log:
        raise EngineRejected(engine, f"refused a silent fallback ({fail_on})")
