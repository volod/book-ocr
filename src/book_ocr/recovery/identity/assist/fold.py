"""Writing the assisted prompt, and folding an agent's proposal into the declarations.

`prepare_assist` writes `identity/pages/` and `identity/prompt.md`. `fold_proposal` refuses a
proposal for another candidate set, keeps a copy as `identity/agent-proposal.json`, and declares
each value the recovered text confirms with `agent` provenance, for a field that holds nothing
and that the operator has not decided. A value read from the image alone is never folded in
here: the operator accepts it in the interactive session.
"""

from dataclasses import dataclass
from pathlib import Path

from book_ocr.contracts.identity import DocumentIdentity, FieldName
from book_ocr.recovery.identity.assist.candidates import candidate_set
from book_ocr.recovery.identity.assist.judge import (
    Judged,
    current_value,
    judge,
    proposal_path,
    read_proposal,
    require_current,
)
from book_ocr.recovery.identity.assist.prompt import write_prompt
from book_ocr.recovery.identity.fields.declared import (
    declare,
    declares,
    no_declarations,
    read_declarations,
    write_declarations,
)
from book_ocr.recovery.identity.identify import IdentifyOptions, identify_run
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.publication.vault.types import BookLoad
from book_ocr.support.fsutil import atomic_write_text


@dataclass(frozen=True, slots=True)
class Folded:
    """Every judged value, the fields that entered as `agent`, and the identity after."""

    judged: list[Judged]
    entered: list[FieldName]
    identity: DocumentIdentity


def scan_label(loaded: BookLoad) -> str:
    return Path(loaded.config.source.original_path).stem


def prepare_assist(run_dir: Path, identity: DocumentIdentity) -> Path:
    """Write the candidate pages and the prompt; return the prompt's path."""
    loaded = load_book(run_dir)
    candidates = candidate_set(run_dir, loaded, write=True)
    return write_prompt(run_dir, scan_label(loaded), identity, candidates)


def store_proposal(run_dir: Path, path: Path) -> Path:
    """Keep the proposal as `identity/agent-proposal.json`, where the record reads it."""
    stored = proposal_path(run_dir)
    if path.resolve() != stored.resolve():
        atomic_write_text(stored, path.read_text(encoding="utf-8"))
    return stored


def fold_proposal(run_dir: Path, path: Path, options: IdentifyOptions | None = None) -> Folded:
    """Check the proposal, declare its text-confirmed values, and identify the run again."""
    proposal = read_proposal(path)
    candidates = candidate_set(run_dir, load_book(run_dir))
    require_current(proposal, candidates)
    store_proposal(run_dir, path)
    identity = identify_run(run_dir, options).identity
    judged = judge(proposal, candidates)
    declared = read_declarations(run_dir) or no_declarations()
    entered: list[FieldName] = []
    for item in judged:
        if item.read_from != "text" or declares(declared, item.field):
            continue
        if current_value(identity.bibliographic, item.field) is not None:
            continue
        declared = declare(declared, item.field, item.value, item.creators)
        entered.append(item.field)
    if entered:
        write_declarations(run_dir, declared)
        identity = identify_run(run_dir, options).identity
    return Folded(judged, entered, identity)
