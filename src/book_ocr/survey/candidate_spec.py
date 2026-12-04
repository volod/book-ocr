"""Shared types and vocabulary for survey candidate declarations."""

from dataclasses import dataclass, field

SURVEY_DATE = "2026-11-19"
# uv resolves every survey environment as of this instant, so a later rerun installs the same set.
EXCLUDE_NEWER = "2026-11-19T00:00:00Z"
SURVEY_PYTHON = "3.12"

STAGE_PREPROCESS = "preprocess"  # dewarp, deskew, illumination, background
STAGE_LAYOUT = "layout"  # regions and reading order
STAGE_OCR = "ocr"
STAGE_FORMULA = "formula"
STAGE_TABLE = "table"
STAGE_CONVERT = "convert"  # whole-page document-to-Markdown converter
STAGE_CORRECT = "correct"  # model-assisted correction (a vision model reading the region)
STAGES = (
    STAGE_PREPROCESS,
    STAGE_LAYOUT,
    STAGE_OCR,
    STAGE_FORMULA,
    STAGE_TABLE,
    STAGE_CONVERT,
    STAGE_CORRECT,
)

ROUTE_VENV = "venv"
ROUTE_OLLAMA = "ollama"
ROUTE_SYSTEM = "system"
ROUTE_DOCKER = "docker"
ROUTE_NONE = "none"

LOCAL = "local"
EXTERNAL = "external"

SMOKE_COMMAND = "command"
SMOKE_RUNNER = "runner"
SMOKE_OLLAMA = "ollama"
SMOKE_SERVED = "served"  # one OpenAI-compatible chat request to the smoke's vLLM server

VLLM_IMAGE = "vllm/vllm-openai:v0.25.1"  # the image Marker 2.2 / Surya 0.23 pin

# Page classes, the pilot's vocabulary (spec: Scanned book recovery).
BODY = "body"
TWO_COLUMN = "two-column"
CURVED = "curved"
SHADOWED = "shadowed"
FORMULA = "formula"
TABLE = "table"
FIGURE = "figure"
ROTATED = "rotated"


@dataclass(frozen=True)
class EnvSpec:
    """An isolated survey environment: its interpreter and its exact top-level pins.

    `index` names a vendor package index and `undated` the packages taken from it. The vendor
    serves them without upload dates, which `--exclude-newer` would otherwise drop, so their
    exact pin is what fixes them. Nothing else comes from the vendor index.
    """

    name: str
    requirements: tuple[str, ...]
    python: str = SURVEY_PYTHON
    index: str | None = None
    undated: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.index and not self.undated:
            raise ValueError(f"{self.name}: a vendor index must name the packages taken from it")


@dataclass(frozen=True)
class VllmServer:
    """A model served by the vLLM image for one smoke: its Hugging Face id and serve arguments."""

    model: str
    args: tuple[str, ...] = ()
    image: str = VLLM_IMAGE


@dataclass(frozen=True)
class LocalServer:
    """A model server started from the candidate's own environment and shared by many reads.

    A per-page engine that starts its model on every call spends longer loading than reading. This
    server starts once for a smoke or a batch of pages and stops after it. `argv` and `env` take
    the smoke's placeholders plus `{port}`, a free loopback port; the server must listen on
    127.0.0.1 only and answer `health` with 200 once it can read.
    """

    argv: tuple[str, ...]
    env: tuple[tuple[str, str], ...] = ()
    health: str = "/health"
    load_timeout_s: float = 900.0


@dataclass(frozen=True)
class Smoke:
    """How a candidate runs on one page.

    `argv` placeholders: `{bin}` the environment's bin directory, `{python}` its interpreter,
    `{runners}` the runner-script directory, `{image}` the page image, `{pdf}` the one-page PDF,
    `{out}` the candidate's output directory. `reading` globs the text output under `{out}`;
    `image_output` globs a preprocessed image, which is then read by Tesseract so a preprocessing
    candidate is judged by what it does to recognition. `fail_on` is a log pattern that marks
    a run failed although it exited 0 -- a tool that silently falls back to a weaker mode.
    `server` starts a vLLM container, or a `LocalServer` from the candidate's environment, before
    the smoke and stops it after; its URL is `{server}`, usable in `argv` and in `env` (extra
    process variables, formatted the same way).
    """

    kind: str
    argv: tuple[str, ...] = ()
    reading: str | None = None
    image_output: str | None = None
    model: str | None = None
    prompt: str | None = None
    timeout_s: float = 900.0
    fail_on: str | None = None
    server: VllmServer | LocalServer | None = None
    env: tuple[tuple[str, str], ...] = ()
    max_image_side: int | None = (
        None  # a served read scales the page down to this, as the tool does
    )


@dataclass(frozen=True)
class Candidate:
    id: str
    name: str
    stages: tuple[str, ...]
    version: str
    licence: str
    locality: str
    route: str
    source: str
    claims: tuple[str, ...]
    env: str | None = None
    smoke: Smoke | None = None
    blocker: str | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)
