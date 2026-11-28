"""Where runtime data lives when a caller does not say.

Every public entry point takes explicit source and output paths. Only the defaults -- the run root
when `--out-dir` is omitted, the isolated tool environments, engine logs -- fall back to the data
root: an explicit value, else the `DATA_DIR` environment variable, else `.data`. A relative value
resolves against the current working directory, so an installed library never reaches into a
checkout. A consuming project that resolves `DATA_DIR` differently sets it before calling.
"""

import os
from pathlib import Path

DATA_DIR_ENV = "DATA_DIR"
DEFAULT_DATA_DIR = ".data"


def resolve_data_dir(value: Path | str | None = None) -> Path:
    """Resolve an explicit data root, or `DATA_DIR`, or `.data`, to an absolute path."""
    configured = value if value is not None else os.environ.get(DATA_DIR_ENV, DEFAULT_DATA_DIR)
    candidate = Path(configured).expanduser()
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    return candidate.resolve()
