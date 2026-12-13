"""Relate recovered results pairwise, identifying a result whose identity is missing or stale."""

from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from book_ocr.contracts.identity import DocumentIdentity
from book_ocr.recovery.identity.current import current_identity
from book_ocr.recovery.identity.record import read_anchors
from book_ocr.recovery.identity.relation import Relation, relate
from book_ocr.recovery.multiscan.results import resolve_run
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.publication.vault.types import BookLoad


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
    """The identity of a result, identified again with the local rules when missing or stale."""
    run_dir = resolve_run(result)
    return run_identity(run_dir, load_book(run_dir))


def run_identity(run_dir: Path, loaded: BookLoad) -> Identity:
    """The current identity of a loaded run, and its anchor hashes."""
    return Identity(run_dir, current_identity(run_dir, loaded), read_anchors(run_dir))


def match_results(results: list[Path]) -> list[Pair]:
    """Every pair of the results, in the order given, with its relation."""
    if len(results) < 2:
        raise ValueError("identify-match needs at least two results")
    loaded = [load_identity(result) for result in results]
    return [
        Pair(left, right, relate(left.record, right.record, left.anchors, right.anchors))
        for left, right in combinations(loaded, 2)
    ]
