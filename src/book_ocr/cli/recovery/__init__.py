"""Commands that run and inspect a recovery: run, status, engines, structure, identify and its
interactive session, review, and the multi-scan compare, merge, and approve."""

# Import order is the order `--help` lists the commands.
# isort: off
from book_ocr.cli.recovery import (  # noqa: F401 -- each module registers its command
    run,
    status,
    engines,
    structure,
    identify,
    scan_identify,
    review_queue,
    scan_compare,
    scan_merge,
    scan_approve,
    recovery_release,
)
# isort: on
