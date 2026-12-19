"""The interactive approval session: checks, sample pages, a second opinion, and a verdict.

The session asks through an injected function, so a terminal, a script, or a test can answer.
It writes the sample files and the agent prompt every time. It folds in an agent verdict file
only when the file judged this exact sample. An approval is refused while a failed check has not
been accepted with a stated reason.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, cast

from book_ocr.contracts.scan_approval import (
    APPROVAL_SCHEMA_ID,
    APPROVAL_SCHEMA_VERSION,
    APPROVAL_VERDICTS,
    ApprovalCheck,
    ApprovalVerdict,
    ApprovalVerdicts,
    OperatorAnswer,
    PageAnswer,
    SamplePage,
    ScanApproval,
)
from book_ocr.recovery.identity.current import current_identity
from book_ocr.recovery.multiscan.approval.artifacts import (
    AGENT_VERDICTS_JSON,
    approval_dir,
    artifact_digests,
    read_agent_verdicts,
    write_approval,
)
from book_ocr.recovery.multiscan.approval.checks import IDENTITY_CHECK, Check, compute_checks
from book_ocr.recovery.multiscan.approval.prompt import write_prompt
from book_ocr.recovery.multiscan.approval.sample import default_seed, draw_sample, sample_digest
from book_ocr.recovery.multiscan.approval.summary import approval_status, render_markdown
from book_ocr.recovery.multiscan.profile import profile_scan
from book_ocr.recovery.pipeline.cache import digest_json
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.review.agent import require_applied

_EXCERPT_CHARS = 300
_SECOND_OPINIONS = ("none", "claude", "other")
_PAGE_ANSWERS = ("match", "mismatch", "skip")
_BAD_AGENT_VERDICTS = frozenset({"major-errors", "missing-content", "wrong-page"})


class Ask(Protocol):
    def __call__(self, question: str, choices: Sequence[str] = (), default: str = "") -> str: ...


Say = Callable[[str], None]


@dataclass(frozen=True, slots=True)
class SessionOptions:
    reviewer: str
    sample_size: int
    seed: int | None = None
    agent_verdicts: Path | None = None
    agent_only: bool = False
    hold: str = ""


def run_session(run_dir: Path, ask: Ask, say: Say, options: SessionOptions) -> ScanApproval | None:
    """Walk the operator through one approval; None when the verdict waits for a second opinion."""
    edited = require_applied(run_dir) if options.agent_only else set()
    config = read_config(run_dir)
    label = Path(config.source.original_path).stem
    loaded = load_book(run_dir)
    profile = profile_scan(run_dir, label, loaded)
    identity = current_identity(run_dir, loaded)
    seed = options.seed if options.seed is not None else default_seed(config.run_id)
    sample = draw_sample(profile, options.sample_size, seed, disagreements=edited)
    if options.agent_only and any(not Path(page.image).is_file() for page in sample):
        raise ValueError("missing sampled page image")
    artifacts = artifact_digests(run_dir, sample if options.agent_only else None)
    digest = sample_digest(sample)
    if options.agent_only:
        digest = digest_json([digest, artifacts])
    prompt = write_prompt(run_dir, label, sample, digest)
    say(f"Approval of {label} ({run_dir})")
    say(f"Book: {identity.citation}")
    say(f"Previous approval: {approval_status(run_dir)[1]}")
    agent = _agent(run_dir, options.agent_verdicts, digest, say)
    answers: list[PageAnswer] = []
    if options.agent_only:
        if agent is None:
            say(f"Agent review required: {prompt}")
            return None
        checks, verdict = _agent_result(
            sample, agent, compute_checks(profile, identity), options.hold
        )
        reviewers = [agent.reviewer]
        reason = options.hold or "Agent-only evaluation of the checks and sampled pages."
    else:
        checks = _walk_checks(compute_checks(profile, identity), ask, say)
        answers = _walk_sample(sample, ask, say)
        if agent is None and not _second_opinion(prompt, run_dir, ask, say):
            return None
        reviewer = ask("Your name for the record", default=options.reviewer).strip() or "operator"
        reviewers = [reviewer, *([agent.reviewer] if agent else [])]
        verdict = _verdict(checks, answers, agent, ask, say)
        reason = ask("A reason or note for the record (optional)", default="").strip()
    approval = ScanApproval(
        schema_id=APPROVAL_SCHEMA_ID,
        schema_version=APPROVAL_SCHEMA_VERSION,
        kind="book-ocr-scan-approval",
        run_id=config.run_id,
        source_sha256=config.source.sha256,
        citation=identity.citation,
        artifacts=artifacts,
        checks=checks,
        seed=seed,
        sample_digest=digest,
        sample=sample,
        answers=answers,
        agent=agent,
        reviewers=reviewers,
        verdict=verdict,
        reason=reason,
        decided_at=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    path = write_approval(run_dir, approval, render_markdown(approval))
    say(f"Recorded {verdict} -> {path}")
    return approval


def _agent(run_dir: Path, given: Path | None, digest: str, say: Say) -> ApprovalVerdicts | None:
    path = given or approval_dir(run_dir) / AGENT_VERDICTS_JSON
    if not path.is_file():
        return None
    verdicts = read_agent_verdicts(path)
    if verdicts.sample_digest != digest:
        say(f"Ignoring {path}: it judged a different sample or different text.")
        return None
    say(f"Second opinion from {verdicts.reviewer}:")
    for page in verdicts.pages:
        say(f"  PDF {page.pdf_page}: {page.verdict}{': ' + page.notes if page.notes else ''}")
    return verdicts


def _walk_checks(found: list[Check], ask: Ask, say: Say) -> list[ApprovalCheck]:
    checks = []
    for check in found:
        say(f"[{check[2]}] {check[1]}: {check[3]}")
        if check[0] == IDENTITY_CHECK:
            check = _confirm_identity(check, ask, say)
        checks.append(_take(check, ask))
    return checks


def _confirm_identity(check: Check, ask: Ask, say: Say) -> Check:
    """The operator confirms the citation; a citation of another book fails the check."""
    if ask("  Does this citation name the book you hold?", ("y", "n"), "y") == "y":
        return check
    say("  Correct the fields with make identify-scan, then run the approval again.")
    return (check[0], check[1], "fail", f"{check[3]}; the operator says it names another book")


def _take(check: Check, ask: Ask) -> ApprovalCheck:
    check_id, title, status, detail = check
    accepted, reason = status == "pass", ""
    if status == "warn":
        accepted = ask("  Accept this finding?", ("y", "n"), "y") == "y"
    elif status == "fail" and ask("  Accept despite the failure?", ("y", "n"), "n") == "y":
        reason = ask("  Why is it acceptable?", default="").strip()
        accepted = bool(reason)
    return ApprovalCheck(
        check_id=check_id, title=title, status=status, detail=detail,
        accepted=accepted, override_reason=reason,
    )  # fmt: skip


def _walk_sample(sample: list[SamplePage], ask: Ask, say: Say) -> list[PageAnswer]:
    answers = []
    for index, page in enumerate(sample, start=1):
        text = Path(page.text).read_text(encoding="utf-8")
        excerpt = " ".join(text.split())[:_EXCERPT_CHARS]
        say(
            f"Page {index}/{len(sample)}: PDF {page.pdf_page}, printed {page.printed or '-'}, {page.why}"
        )
        say(f"  image: {page.image}")
        say(f"  text:  {page.text}")
        say(f"  begins: {excerpt}")
        answer = ask("  Does the text match the page image?", _PAGE_ANSWERS, "skip")
        note = ask("  What is wrong?", default="").strip() if answer == "mismatch" else ""
        chosen = cast(OperatorAnswer, "skipped" if answer == "skip" else answer)
        answers.append(PageAnswer(pdf_page=page.pdf_page, answer=chosen, note=note))
    return answers


def _second_opinion(prompt: Path, run_dir: Path, ask: Ask, say: Say) -> bool:
    """False when the operator wants to wait for an agent before deciding."""
    choice = ask("Ask a second opinion before deciding?", _SECOND_OPINIONS, "none")
    if choice == "none":
        return True
    verdicts = approval_dir(run_dir) / AGENT_VERDICTS_JSON
    if choice == "claude":
        say(f'Run Claude Code in this project and ask: "Follow the instructions in {prompt}".')
    else:
        say(f"Give {prompt} and the files it names to a model that reads images.")
    say(f"It writes {verdicts}. Then run the approval again to fold its verdicts in.")
    return ask("Record a verdict now anyway?", ("y", "n"), "n") == "y"


def _verdict(
    checks: list[ApprovalCheck],
    answers: list[PageAnswer],
    agent: ApprovalVerdicts | None,
    ask: Ask,
    say: Say,
) -> ApprovalVerdict:
    blocking = [check.title for check in checks if check.status == "fail" and not check.accepted]
    doubtful = any(answer.answer == "mismatch" for answer in answers) or any(
        page.verdict in _BAD_AGENT_VERDICTS for page in (agent.pages if agent else [])
    )
    suggested = "needs-work" if blocking or doubtful else "approved"
    while True:
        chosen = ask("Verdict", APPROVAL_VERDICTS, suggested)
        if chosen != "approved" or not blocking:
            return cast(ApprovalVerdict, chosen)
        say(f"Approval needs these failed checks accepted with a reason: {', '.join(blocking)}")


def _agent_result(
    sample: list[SamplePage], agent: ApprovalVerdicts, found: list[Check], hold: str
) -> tuple[list[ApprovalCheck], ApprovalVerdict]:
    if not sample or sorted(p.pdf_page for p in sample) != sorted(v.pdf_page for v in agent.pages):
        raise ValueError("agent must judge every sampled page exactly once")
    if not agent.reviewer.strip() or agent.reviewer.startswith("<"):
        raise ValueError("name the reviewing agent")
    checks = [
        ApprovalCheck(
            check_id=key,
            title=title,
            status=status,
            detail=detail,
            accepted=status == "pass",
            override_reason="",
        )
        for key, title, status, detail in found
    ]
    clean = all(c.accepted for c in checks) and all(v.verdict == "match" for v in agent.pages)
    return checks, "approved" if clean and not hold else "needs-work"
