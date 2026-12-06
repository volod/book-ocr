"""Start a candidate's own model server once, read many pages through it, and always stop it.

MinerU on CUDA starts vLLM inside every page's process, which spends about three quarters of each
page loading. Its environment also ships an OpenAI-compatible server, so a smoke or a batch of
pages starts that server once and every page's command reaches it as `{server}`. The server runs
from the candidate's environment with the survey's caches, listens on the loopback only, and is
stopped with its whole process group -- vLLM's engine core included -- when the reads end, however
they ended. A Docker-served candidate keeps its container lifecycle in `vllm_server`.
"""

import logging
import os
import signal
import subprocess
import time
from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, suppress
from pathlib import Path

from book_ocr.recovery.evaluation.survey.candidates.catalog import LocalServer, VllmServer
from book_ocr.recovery.evaluation.survey.envs import tool_environment
from book_ocr.recovery.evaluation.survey.servers import vllm as vllm_server
from book_ocr.recovery.evaluation.survey.servers.vllm import HEALTH_POLL_S, ServerError, free_port

logger = logging.getLogger(__name__)

LOOPBACK_HOST = "127.0.0.1"
STOP_GRACE_S = 30.0  # SIGTERM first; a server still running after this is killed
HEALTH_TIMEOUT_S = 5.0


def running_server(
    server: VllmServer | LocalServer,
    label: str,
    data_dir: Path,
    log_path: Path,
    values: Mapping[str, str],
) -> AbstractContextManager[str]:
    """The server's base URL for the duration of the block, whichever kind of server it is."""
    if isinstance(server, LocalServer):
        return running_local_server(server, data_dir, log_path, values)
    return vllm_server.running_server(server, label, data_dir, log_path)


@contextmanager
def running_local_server(
    server: LocalServer, data_dir: Path, log_path: Path, values: Mapping[str, str]
) -> Iterator[str]:
    """Start the server from the candidate's environment and yield its URL once healthy."""
    port = free_port()
    filled = {**values, "port": str(port)}
    command = [part.format(**filled) for part in server.argv]
    bin_dir = Path(values["bin"]) if values.get("bin") else None
    env = tool_environment(data_dir, bin_dir)
    env.update({name: template.format(**filled) for name, template in server.env})
    base = f"http://{LOOPBACK_HOST}:{port}"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8") as log:
        try:
            process = subprocess.Popen(
                command, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
            )
        except OSError as exc:
            raise ServerError(f"the local server could not start: {exc}") from None
        started = time.monotonic()
        try:
            _wait_healthy(process, base + server.health, started + server.load_timeout_s)
            logger.info("local server %s ready in %.1f s", base, time.monotonic() - started)
            yield base
        finally:
            _stop(process)


def _wait_healthy(process: subprocess.Popen[bytes], url: str, deadline: float) -> None:
    import httpx

    while time.monotonic() < deadline:
        code = process.poll()
        if code is not None:
            raise ServerError(f"the local server exited with code {code} during startup")
        try:
            if httpx.get(url, timeout=HEALTH_TIMEOUT_S).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(HEALTH_POLL_S)
    raise ServerError(f"the local server was not healthy at {url} before its load timeout")


def _stop(process: subprocess.Popen[bytes]) -> None:
    """Stop the server's whole process group: SIGTERM, then SIGKILL whatever is left.

    The group is signalled even when the server itself already exited: a server that died during
    startup can leave a child -- vLLM's engine core -- holding the GPU.
    """
    _signal_group(process.pid, signal.SIGTERM)
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=STOP_GRACE_S)
    _signal_group(process.pid, signal.SIGKILL)
    process.wait()


def _signal_group(pid: int, sig: signal.Signals) -> None:
    with suppress(ProcessLookupError):  # the group already exited
        os.killpg(pid, sig)
