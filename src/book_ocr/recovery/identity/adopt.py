"""Adopt another result's bibliographic fields when the two hold the same text."""

from pathlib import Path

from book_ocr.recovery.identity.fields.declared import (
    adoption,
    read_declarations,
    with_adoption,
    write_declarations,
)
from book_ocr.recovery.identity.match import load_identity
from book_ocr.recovery.identity.relation import relate

ADOPTABLE = frozenset({"same-edition", "same-text", "part-of", "same-scan"})


def adopt_fields(run_dir: Path, other: Path) -> str:
    """Write the other result's fields as this run's declarations; refuse unrelated text."""
    mine = load_identity(run_dir)
    theirs = load_identity(other)
    relation = relate(mine.record, theirs.record, mine.anchors, theirs.anchors)
    if relation.kind not in ADOPTABLE:
        raise ValueError(
            f"refusing to adopt: the results read as {relation.kind} ({relation.reason})"
        )
    if theirs.record.level in ("content", "scan"):
        raise ValueError("refusing to adopt: the other result has no bibliographic fields")
    write_declarations(run_dir, with_adoption(read_declarations(run_dir), adoption(theirs.record)))
    return relation.kind
