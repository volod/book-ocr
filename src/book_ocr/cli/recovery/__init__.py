"""Commands that run and inspect a recovery: run, status, engines, structure, review."""

# Import order is the order `--help` lists the commands.
# isort: off
from book_ocr.cli.recovery import (  # noqa: F401 -- each module registers its command
    run,
    status,
    engines,
    structure,
    review_queue,
)
# isort: on
