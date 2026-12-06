"""Commands that evaluate recovery: score, compare, pilots, and the survey."""

# Import order is the order `--help` lists the commands.
# isort: off
from book_ocr.cli.evaluation import (  # noqa: F401 -- each module registers its command
    score,
    survey,
    pilot,
    pilot_run,
    pilot_review,
    compare,
)
# isort: on
