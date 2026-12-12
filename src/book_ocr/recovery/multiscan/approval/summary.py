"""The Markdown summary of an approval, and whether an approval still holds."""

from pathlib import Path

from book_ocr.contracts.scan_approval import ScanApproval
from book_ocr.recovery.multiscan.approval.artifacts import read_approval, stale_artifacts


def approval_status(run_dir: Path) -> tuple[bool, str]:
    """(holds, sentence): an approval holds when it says approved and nothing it judged changed."""
    approval = read_approval(run_dir)
    if approval is None:
        return False, "no approval recorded"
    stale = stale_artifacts(run_dir, approval)
    when = f"{approval.verdict} by {', '.join(approval.reviewers)} at {approval.decided_at}"
    if stale:
        return False, f"{when}; stale: changed since then: {', '.join(stale)}"
    return approval.verdict == "approved", f"{when}; current"


def render_markdown(approval: ScanApproval) -> str:
    lines = [
        "# Approval",
        "",
        f"- Book: {approval.citation}",
        f"- Verdict: **{approval.verdict}**",
        f"- Reviewers: {', '.join(approval.reviewers)}",
        f"- Decided: {approval.decided_at}",
        f"- Run: `{approval.run_id}`, source sha256 `{approval.source_sha256}`",
    ]
    if approval.reason:
        lines.append(f"- Reason: {approval.reason}")
    lines += [
        "",
        "## Checks",
        "",
        "| Check | Status | Detail | Accepted |",
        "| --- | --- | --- | --- |",
    ]
    lines += _check_rows(approval)
    lines += ["", f"## Sample (seed {approval.seed})", ""]
    lines += ["| PDF page | Printed | Why | Operator | Agent |", "| --- | --- | --- | --- | --- |"]
    lines += _sample_rows(approval)
    lines += ["", "## Artifacts judged", ""]
    lines += [f"- {name}: `{digest}`" for name, digest in sorted(approval.artifacts.items())]
    lines.append("")
    return "\n".join(lines)


def _check_rows(approval: ScanApproval) -> list[str]:
    rows = []
    for check in approval.checks:
        accepted = "yes" if check.accepted else "no"
        if check.override_reason:
            accepted += f" ({check.override_reason})"
        rows.append(f"| {check.title} | {check.status} | {check.detail} | {accepted} |")
    return rows


def _sample_rows(approval: ScanApproval) -> list[str]:
    agent = {page.pdf_page: page for page in approval.agent.pages} if approval.agent else {}
    answers = {answer.pdf_page: answer for answer in approval.answers}
    rows = []
    for page in approval.sample:
        answer = answers.get(page.pdf_page)
        verdict = agent.get(page.pdf_page)
        said = "-" if answer is None else _with_note(answer.answer, answer.note)
        found = "-" if verdict is None else _with_note(verdict.verdict, verdict.notes)
        rows.append(f"| {page.pdf_page} | {page.printed or '-'} | {page.why} | {said} | {found} |")
    return rows


def _with_note(value: str, note: str) -> str:
    return f"{value}: {note}" if note else value
