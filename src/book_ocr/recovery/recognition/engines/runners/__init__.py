"""Runner scripts executed inside an engine's own environment.

The run imports only their location, `RUNNERS_DIR`; the in-process Docling lane is the one
exception that imports `baseline_docling` directly.
"""

from pathlib import Path

RUNNERS_DIR = Path(__file__).resolve().parent
