"""Relate recovered results pairwise, identifying any result that has no identity yet."""

from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from book_ocr.contracts.identity import DocumentIdentity
from book_ocr.recovery.identity.identify import identify_run
from book_ocr.recovery.identity.record import read_anchors, read_identity
from book_ocr.recovery.identity.relation import Relation, relate
from book_ocr.recovery.multiscan.results import resolve_run


@dataclass(frozen=True, slots=True)
class Identity:
    """One result's run, its identity record, and its anchor hashes."""

    run_dir: Path
    record: DocumentIdentity
    anchors: frozenset[int]


@dataclass(frozen=True, slots=True)
class Pair:
    left: Identity
    right: Identity
    relation: Relation


def load_identity(result: Path) -> Identity:
    """The identity of a result, identified now with the local rules when it has none."""
    run_dir = resolve_run(result)
    record = read_identity(run_dir)
    if record is None:
        record = identify_run(run_dir).identity
    return Identity(run_dir, record, read_anchors(run_dir))


def match_results(results: list[Path]) -> list[Pair]:
    """Every pair of the results, in the order given, with its relation."""
    if len(results) < 2:
        raise ValueError("identify-match needs at least two results")
    loaded = [load_identity(result) for result in results]
    return [
        Pair(left, right, relate(left.record, right.record, left.anchors, right.anchors))
        for left, right in combinations(loaded, 2)
    ]
