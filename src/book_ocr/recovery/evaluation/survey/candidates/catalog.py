"""The surveyed candidates for every recovery stage, and how each one installs and smokes.

A candidate's row says which stages it serves, its version and
licence, whether it runs locally, its install route, the page classes it CLAIMS to handle (the
pilot measures them; this row only records the claim), and its smoke. A candidate that cannot run
here stays in the table with the reason, so the shortlist's absences are as auditable as its rows.

Install routes:

- `venv` -- an isolated virtualenv under `$DATA_DIR/venvs/book-<env>/`, resolved by uv with
  exact top-level pins and `--exclude-newer` at the survey cutoff, so a rerun resolves the same
  set. Every candidate here pins its own torch/onnxruntime stack, which is why none of them is a
  shared dependency.
- `ollama` -- a model tag the local Ollama daemon serves.
- `system` -- a binary provided by the host, such as Tesseract.
- `docker` -- a model served by the pinned vLLM image under the NVIDIA Container Toolkit, with
  a compatible GPU driver; the survey starts and stops the container itself (`vllm_server`).
- `none` -- surveyed and not installed: the row's `blocker` says why and what would reopen it.

Licence and locality are recorded as the upstream states them on the survey date; they are not a
licence determination (the spec leaves that to the operator).
"""

from book_ocr.recovery.evaluation.survey.candidates.classical import CLASSICAL_CANDIDATES
from book_ocr.recovery.evaluation.survey.candidates.converters import CONVERTERS_CANDIDATES
from book_ocr.recovery.evaluation.survey.candidates.docling import DOCLING_CANDIDATES
from book_ocr.recovery.evaluation.survey.candidates.other import OTHER_CANDIDATES
from book_ocr.recovery.evaluation.survey.candidates.served import SERVED_CANDIDATES
from book_ocr.recovery.evaluation.survey.candidates.spec import (
    EXCLUDE_NEWER,
    ROUTE_DOCKER,
    ROUTE_NONE,
    ROUTE_OLLAMA,
    ROUTE_SYSTEM,
    ROUTE_VENV,
    SMOKE_COMMAND,
    SMOKE_OLLAMA,
    SMOKE_SERVED,
    STAGES,
    SURVEY_DATE,
    Candidate,
    EnvSpec,
    LocalServer,
    Smoke,
    VllmServer,
)

ENVS: dict[str, EnvSpec] = {
    spec.name: spec
    for spec in (
        EnvSpec(
            "light",
            (
                "opencv-python-headless==5.1.0.95",
                "page-dewarp==0.3.4",
                "rapidocr==3.10.0",
                "onnxruntime==1.32.0",
                "ocrmypdf==17.14.2",
            ),
        ),
        EnvSpec("mineru", ("mineru==4.2.3",)),
        # The same MinerU on CUDA: the bundled llama.cpp ships only Vulkan and CPU backends and
        # refuses CUDA, so the CUDA route is MinerU's vLLM engine with Torch small models.
        # mineru-vl-utils' logits processor needs vLLM >=0.19.1,<0.31.0.
        EnvSpec("mineru-cuda", ("mineru[torch]==4.2.3", "vllm==0.30.0")),
        EnvSpec("docling", ("docling==2.150.1",)),
        EnvSpec(
            "pdf-docling",
            (
                "docling[rapidocr]==2.150.1",
                "rapidocr==3.10.0",
                "onnxruntime==1.32.0",
                "torch==2.15.0+cpu",
                "torchvision==0.29.2+cpu",
            ),
            index="https://download.pytorch.org/whl/cpu",
            undated=("torch", "torchvision"),
        ),
        EnvSpec(
            "pdf-unstructured",
            (
                "unstructured[pdf]==0.27.6",
                "torch==2.15.0+cpu",
                "torchvision==0.29.2+cpu",
                "en-core-web-sm @ https://github.com/explosion/spacy-models/releases/download/"
                "en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"
                "#sha256=1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85",
            ),
            index="https://download.pytorch.org/whl/cpu",
            undated=("torch", "torchvision"),
        ),
        EnvSpec("pdf-markitdown", ("markitdown[pdf]==0.1.5",)),
        EnvSpec("marker", ("marker-pdf==2.2.0",)),
        EnvSpec(
            "paddle",
            (
                "paddleocr[doc-parser]==3.7.0",
                "transformers==5.23.0",
                "torch==2.15.0",
                "torchvision==0.29.2",
                "onnxruntime-gpu==1.32.0",
            ),
        ),
        # The PaddlePaddle framework itself (CUDA 13.0 build, runs on sm_120), for the pipelines
        # whose Transformers port is incomplete.
        EnvSpec(
            "paddle-fw",
            ("paddleocr[doc-parser]==3.7.0", "paddlepaddle-gpu==3.4.0"),
            index="https://www.paddlepaddle.org.cn/packages/stable/cu130/",
            undated=("paddlepaddle-gpu",),
        ),
    )
}

CANDIDATES: tuple[Candidate, ...] = (
    *CLASSICAL_CANDIDATES,
    *DOCLING_CANDIDATES,
    *CONVERTERS_CANDIDATES,
    *SERVED_CANDIDATES,
    *OTHER_CANDIDATES,
)


__all__ = [
    "CANDIDATES",
    "ENVS",
    "EXCLUDE_NEWER",
    "ROUTE_DOCKER",
    "ROUTE_NONE",
    "ROUTE_OLLAMA",
    "ROUTE_SYSTEM",
    "ROUTE_VENV",
    "SMOKE_COMMAND",
    "SMOKE_OLLAMA",
    "SMOKE_SERVED",
    "STAGES",
    "SURVEY_DATE",
    "Candidate",
    "EnvSpec",
    "LocalServer",
    "Smoke",
    "VllmServer",
]
