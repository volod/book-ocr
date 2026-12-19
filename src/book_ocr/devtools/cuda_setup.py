"""Run directly with the isolated MinerU interpreter before fetching weights."""

import importlib
import logging
import os
import socket
import subprocess
import sys
import sysconfig
from collections.abc import Callable
from pathlib import Path

_LOG = logging.getLogger(__name__)
_TIMEOUT = 30


def _command(args: list[str], source: str = "") -> None:
    subprocess.run(args, input=source, text=True, check=True, timeout=_TIMEOUT)


def _headers() -> None:
    include = sysconfig.get_path("include")
    _command(
        [os.environ.get("CC", "gcc"), "-I", include, "-x", "c", "-fsyntax-only", "-"],
        "#include <Python.h>\n",
    )


def _cpp() -> None:
    _command(
        [os.environ.get("CXX", "g++"), "-x", "c++", "-std=c++17", "-fsyntax-only", "-"],
        "#include <vector>\n",
    )


def _loopback() -> None:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))


def _attention() -> None:
    torch = importlib.import_module("torch")
    attention = importlib.import_module("vllm.vllm_flash_attn")
    _LOG.info("CUDA device: %s", torch.cuda.get_device_name())
    q = torch.ones((2, 1, 64), dtype=torch.float16, device="cuda")
    offsets = torch.tensor([0, 2], dtype=torch.int32, device="cuda")
    out = attention.flash_attn_varlen_func(q, q, q, 2, offsets, 2, offsets, fa_version=2)
    torch.testing.assert_close(out, q)


def _triton() -> None:
    driver = importlib.import_module("triton.runtime.driver")
    driver.driver.active.get_current_target()


def _flashinfer() -> None:
    home = os.getenv("CUDA_HOME")
    nvcc = str(Path(home) / "bin" / "nvcc") if home else "nvcc"
    _command([nvcc, "--version"])
    torch = importlib.import_module("torch")
    sampling = importlib.import_module("flashinfer.sampling")
    probs = torch.zeros((1, 128), device="cuda")
    probs[0, 0] = 1
    if sampling.top_k_top_p_sampling_from_probs(probs, 4, 0.9).item() != 0:
        raise RuntimeError("incorrect FlashInfer sample")


def _native() -> None:
    torch = importlib.import_module("torch")
    probs = torch.tensor([[1.0, 0.0]], device="cuda")
    if torch.multinomial(probs, 1).item() != 0:
        raise RuntimeError("incorrect CUDA sample")


def checks() -> list[tuple[str, Callable[[], None]]]:
    version = f"{sys.version_info.major}.{sys.version_info.minor}"
    probes = [
        ("NVIDIA driver", lambda: _command(["nvidia-smi", "-L"])),
        (f"C compiler and Python.h (python{version}-dev or equivalent)", _headers),
        ("C++17 compiler and headers", _cpp),
        ("Ninja (ninja-build)", lambda: _command(["ninja", "--version"])),
        ("loopback server", _loopback),
        ("Triton CUDA driver", _triton),
        ("vLLM FlashAttention CUDA kernel", _attention),
    ]
    if os.getenv("VLLM_USE_FLASHINFER_SAMPLER") == "0":
        probes.append(("native CUDA sampler (explicit)", _native))
    else:
        probes.append(
            (
                "FlashInfer sampler (check CUDA_HOME or set VLLM_USE_FLASHINFER_SAMPLER=0)",
                _flashinfer,
            )
        )
    return probes


def main() -> int:
    failed = False
    for name, probe in checks():
        try:
            probe()
        except Exception as exc:
            _LOG.error("FAILED %s: %s", name, exc)
            failed = True
        else:
            _LOG.info("OK %s", name)
    return int(failed)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    sys.exit(main())
