"""Commands that publish a run: vault, validation, projection, and package."""

# Import order is the order `--help` lists the commands.
# isort: off
from book_ocr.cli.publication import (  # noqa: F401 -- each module registers its command
    render,
    validate,
    project,
    package,
)
# isort: on
