"""Process-level behavior of the `book-ocr` command: logging, Ctrl-C, and crash reporting.

The app runs in Typer's standalone mode, so usage errors print Typer's message and exit 2, and
the exit status is read back from `SystemExit` rather than raised. A Ctrl-C exits 130 with one
line, and an unexpected error is logged with its traceback. `LOG_LEVEL=debug` raises the console
level and shows per-stage events.
"""

import logging
import os
import sys
from collections.abc import Sequence

import typer

LOG_LEVEL_ENV = "LOG_LEVEL"
INTERRUPT_EXIT = 130  # 128 + SIGINT
_LOG = logging.getLogger("book_ocr")
_NOISY_LOGGERS = ("httpx", "httpcore", "urllib3", "filelock", "huggingface_hub")


def configure_logging() -> None:
    """Set up root logging once. `LOG_LEVEL=debug` raises the level and the library noise."""
    if logging.getLogger().handlers:
        return
    level_name = os.environ.get(LOG_LEVEL_ENV, "INFO").upper()
    level = logging.getLevelNamesMapping().get(level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    if level > logging.DEBUG:
        for name in _NOISY_LOGGERS:
            logging.getLogger(name).setLevel(logging.WARNING)


def run_app(app: typer.Typer, argv: Sequence[str] | None, prog_name: str) -> int:
    """Run ``app`` and return its exit status instead of raising."""
    configure_logging()
    args = list(argv) if argv is not None else None
    try:
        app(args=args, prog_name=prog_name)
    except SystemExit as exc:
        if exc.code is None:
            return 0
        return exc.code if isinstance(exc.code, int) else 1
    except KeyboardInterrupt:
        sys.stderr.write("\n[book-ocr] interrupted (Ctrl-C) -- shutting down cleanly.\n")
        return INTERRUPT_EXIT
    except Exception:
        _LOG.exception("unhandled error")
        sys.stderr.write("[book-ocr] FAILED -- see the traceback above (LOG_LEVEL=debug).\n")
        return 1
    return 0
