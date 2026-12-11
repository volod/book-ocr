"""The interactive identification session: every field, its evidence, and the operator's call.

The session asks through the approval session's injected `Ask`, so a terminal, a script, or a
test can answer. It writes the candidate pages and the prompt every time, and offers the
proposal of an agent only when it answered this candidate set. For each field the operator
keeps the value, accepts the agent's, corrects it, or clears it. A value read from the image
alone enters only by that acceptance. The decisions go to `identity/declared.json`, so they
survive every recomputation.
"""

from dataclasses import dataclass, field
from pathlib import Path

from book_ocr.contracts.identity import (
    CREATOR_ROLES,
    FIELD_NAMES,
    Creator,
    DocumentIdentity,
    Evidence,
    FieldName,
    FieldValue,
    IdentityDeclarations,
)
from book_ocr.recovery.identity.assist.candidates import CandidateSet, candidate_set
from book_ocr.recovery.identity.assist.fold import scan_label, store_proposal
from book_ocr.recovery.identity.assist.judge import (
    UNREADABLE,
    Judged,
    current_value,
    judge,
    proposal_path,
    read_proposal,
)
from book_ocr.recovery.identity.assist.prompt import write_prompt
from book_ocr.recovery.identity.assist.show import describe, note_of
from book_ocr.recovery.identity.fields.declared import (
    clear,
    declare,
    declares,
    no_declarations,
    read_declarations,
    write_declarations,
)
from book_ocr.recovery.identity.fields.model import normalized_value
from book_ocr.recovery.identity.fields.names import split_name
from book_ocr.recovery.identity.identify import IdentifyOptions, identify_run
from book_ocr.recovery.multiscan.approval.session import Ask, Say
from book_ocr.recovery.publication.vault.load import load_book

_SECOND_OPINIONS = ("none", "claude", "other")
_YES_NO = ("y", "n")


@dataclass(frozen=True, slots=True)
class IdentifySessionOptions:
    reviewer: str
    proposal: Path | None = None
    identify: IdentifyOptions = field(default_factory=IdentifyOptions)


@dataclass(frozen=True, slots=True)
class _Field:
    """What the operator sees for one field and what an answer may name."""

    name: FieldName
    identity: DocumentIdentity
    agent: Judged | None
    candidates: CandidateSet
    operator: str
    pages: int


def run_identify_session(
    run_dir: Path, ask: Ask, say: Say, options: IdentifySessionOptions
) -> DocumentIdentity | None:
    """Walk the operator through every field; None when nothing was recorded on purpose."""
    identity = identify_run(run_dir, options.identify).identity
    loaded = load_book(run_dir)
    candidates = candidate_set(run_dir, loaded, write=True)
    prompt = write_prompt(run_dir, scan_label(loaded), identity, candidates)
    say(f"Identification of {scan_label(loaded)} ({run_dir})")
    say(f"Citation now: {identity.citation}")
    pages = ", ".join(str(page.pdf_page) for page in candidates.pages) or "none"
    say(f"Level {identity.level}; candidate PDF pages: {pages}")
    agent = _agent(run_dir, options.proposal, candidates, say)
    if agent is None and not _second_opinion(prompt, run_dir, ask, say):
        return None
    operator = ask("Your name for the record", default=options.reviewer).strip() or "operator"
    before = read_declarations(run_dir) or no_declarations()
    declared = before
    for name in FIELD_NAMES:
        item = _Field(
            name,
            identity,
            (agent or {}).get(name),
            candidates,
            operator,
            loaded.config.source.page_count,
        )
        declared = _walk_field(item, declared, ask, say)
    if declared == before:
        say("No field changed; nothing recorded.")
        return identity
    if ask("Record these decisions?", _YES_NO, "y") != "y":
        say("Nothing recorded.")
        return None
    path = write_declarations(run_dir, declared)
    identity = identify_run(run_dir, options.identify).identity
    say(f"Recorded the decisions -> {path}")
    say(f"Citation: {identity.citation}")
    return identity


def _agent(
    run_dir: Path, given: Path | None, candidates: CandidateSet, say: Say
) -> dict[FieldName, Judged] | None:
    path = given or proposal_path(run_dir)
    if not path.is_file():
        return None
    try:
        proposal = read_proposal(path)
    except ValueError as exc:
        say(f"Ignoring {path}: it is not an identity proposal ({exc}).")
        return None
    if proposal.candidate_digest != candidates.digest:
        say(f"Ignoring {path}: it answered another candidate set or other recovered text.")
        return None
    store_proposal(run_dir, path)
    say(f"Second opinion from {proposal.reviewer}{': ' + proposal.notes if proposal.notes else ''}")
    return {item.field: item for item in judge(proposal, candidates)}


def _second_opinion(prompt: Path, run_dir: Path, ask: Ask, say: Say) -> bool:
    """False when the operator wants to wait for an agent before deciding."""
    choice = ask("Ask a second opinion before deciding?", _SECOND_OPINIONS, "none")
    if choice == "none":
        return True
    if choice == "claude":
        say(f'Run Claude Code in this project and ask: "Follow the instructions in {prompt}".')
    else:
        say(f"Give {prompt} and the folder it names to a model that reads page images.")
    say(f"It writes {proposal_path(run_dir)}. Then run the session again to see its values.")
    return ask("Decide the fields now anyway?", _YES_NO, "n") == "y"


def _walk_field(
    item: _Field, declared: IdentityDeclarations, ask: Ask, say: Say
) -> IdentityDeclarations:
    _show(item, say)
    agent = item.agent
    current = current_value(item.identity.bibliographic, item.name)
    acceptable = agent is not None and agent.read_from != "refused"
    acceptable = acceptable and agent is not None and agent.normalized() != current
    choices = ["keep", *(["accept"] if acceptable else []), "correct"]
    if current is not None or declares(declared, item.name):
        choices.append("clear")
    default = "accept" if acceptable and current is None else "keep"
    choice = ask(f"  Decide {item.name}", tuple(choices), default)
    if choice == "accept" and agent is not None:
        return _accept(declared, agent, item)
    if choice == "clear":
        return clear(declared, item.name)
    if choice == "correct":
        return _correct(declared, item, ask, say)
    return declared


def _show(item: _Field, say: Say) -> None:
    """The field's value and evidence, the agent's reading, and the other rejected values."""
    say(f"{item.name}: {describe(item.identity.bibliographic, item.name)}")
    agent = item.agent
    if agent is not None:
        say(f"  agent: {agent.proposed!r} on PDF {agent.pdf_page} ({note_of(agent)})")
    for rejected in item.identity.rejected:
        if rejected.field == item.name and (agent is None or rejected.value != agent.proposed):
            say(f"  rejected: {rejected.value!r} ({rejected.reason})")


def _accept(declared: IdentityDeclarations, agent: Judged, item: _Field) -> IdentityDeclarations:
    value = agent.value
    if value is not None:
        value = value.model_copy(update={"note": f"{value.note}; accepted by {item.operator}"})
    return declare(declared, item.name, value, agent.creators)


def _correct(
    declared: IdentityDeclarations, item: _Field, ask: Ask, say: Say
) -> IdentityDeclarations:
    if item.name == "creators":
        names = [
            " ".join(n.split()) for n in ask("  Creators as printed, separated by ';'").split(";")
        ]
        names = [name for name in names if name]
        if not names:
            say("  Nothing entered; the field is kept.")
            return declared
        role = ask("  Role", CREATOR_ROLES, "author")
        evidence = _evidence(item, ask, say, names[0])
        creators = [
            Creator(
                name=name,
                family=name if role == "organization" else split_name(name)[0],
                given="" if role == "organization" else split_name(name)[1],
                role=role,  # type: ignore[arg-type]
                provenance="operator",
                evidence=evidence,
            )
            for name in names
        ]
        return declare(declared, "creators", creators=creators)
    while True:
        text = " ".join(ask("  Value as printed", default="").split())
        if not text:
            say("  Nothing entered; the field is kept.")
            return declared
        normalized = normalized_value(item.name, text)
        if normalized is not None:
            break
        say(f"  {UNREADABLE.get(item.name, 'nothing readable in the value')}; enter it again.")
    evidence = _evidence(item, ask, say, text)
    note = ask("  A note for the record (optional)", default="").strip()
    value = FieldValue(
        value=text,
        normalized=normalized,
        provenance="operator",
        evidence=evidence,
        note=f"declared by {item.operator}{': ' + note if note else ''}",
    )
    return declare(declared, item.name, value)


def _evidence(item: _Field, ask: Ask, say: Say, quote: str) -> list[Evidence]:
    """The PDF page the operator read the value on, or none for a value from elsewhere."""
    while True:
        answer = ask("  PDF page that prints it (blank when none)", default="").strip()
        if not answer:
            return []
        if answer.isdigit() and 1 <= int(answer) <= item.pages:
            page = item.candidates.text_page(int(answer))
            if page is not None:
                return [page.evidence(quote)]
            return [Evidence(pdf_page=int(answer), quote=quote)]
        say(f"  Enter a PDF page from 1 to {item.pages}, or nothing.")
