"""Validate the agent handoff and report coverage without transcribed content."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any, get_args

from book_ocr.contracts.classes import PilotSelection
from book_ocr.contracts.pilot_review import CHECK_FIELDS, PilotAgentCheck, Verdict
from book_ocr.recovery.evaluation.metrics.reference.flow import is_flow_page
from book_ocr.recovery.evaluation.pilot.agent.check import (
    AGENT_CHECK_DIRNAME,
    check_path,
    checks_digest,
    read_check,
    required_verdicts,
)
from book_ocr.recovery.recognition.engines.image import png_size

if TYPE_CHECKING:
    from book_ocr.recovery.evaluation.pilot.session import Review

type Counts = dict[str, dict[str, int]]


@dataclass(frozen=True)
class AgentReport:
    pages: int
    complete_pages: int
    revisions: int
    predraft_sha256: str
    agent_check_sha256: str | None
    incomplete: dict[str, list[str]]
    by_field: Counts
    by_page_class: dict[str, Counts]


def _counts(counter: Counter[tuple[str, str]]) -> Counts:
    states = (*get_args(Verdict), "unchecked")
    return {field: {state: counter[field, state] for state in states} for field in CHECK_FIELDS}


def _fields(
    predraft: dict[str, Any], check: PilotAgentCheck | None
) -> tuple[Counter[tuple[str, str]], list[str]]:
    page = predraft if check is None else check.page
    given = {} if check is None else {(v.item_id, v.field): v.verdict for v in check.verdicts}
    counts: Counter[tuple[str, str]] = Counter()
    missing = []
    for item, field in required_verdicts(page, predraft):
        state = given.get((item, field))
        counts[field, state or "unchecked"] += 1
        if state is None:
            missing.append(f"{item or 'page'}:{field}")
    return counts, missing


def verify(review: "Review", pilot: Path | None) -> AgentReport:
    """Read the immutable inputs and every appended check, then count current verdicts."""
    if pilot is not None:
        _verify_pilot(review, pilot)
    review.verify_predraft()
    for entry in review.manifest.pages:
        draft = review.predraft(entry.id)
        if not is_flow_page(draft):
            raise ValueError(f"{entry.id} pre-draft is not a version 2 reference page")
        review.accepted_page(entry.id, draft, require_latex=False)
        if png_size(review.scan(entry.id)) != (draft["width"], draft["height"]):
            raise ValueError(f"{entry.id} pre-draft dimensions differ from the scan")
    latest, revisions = _validated_checks(review)
    return _summarize(review, latest, revisions)


def _validated_checks(review: "Review") -> tuple[dict[str, PilotAgentCheck], int]:
    files = sorted((review.root / AGENT_CHECK_DIRNAME).glob("*/*.json"))
    latest = {}
    versions: Counter[str] = Counter()
    for path in files:
        page_id = path.parent.name
        versions[page_id] += 1
        revision = versions[page_id]
        if page_id not in review.pages or path != check_path(review.root, page_id, revision):
            raise ValueError(f"unexpected agent check file {page_id}/{path.name}")
        check = read_check(review.root, page_id, revision)
        if check.page_id != page_id:
            raise ValueError(f"{page_id}/{path.name} contains a check for {check.page_id}")
        review.validate_agent_check(check)
        latest[page_id] = check
    return latest, len(files)


def _summarize(review: "Review", latest: dict[str, PilotAgentCheck], revisions: int) -> AgentReport:
    total: Counter[tuple[str, str]] = Counter()
    groups: dict[str, Counter[tuple[str, str]]] = defaultdict(Counter)
    incomplete = {}
    for entry in review.manifest.pages:
        counts, missing = _fields(review.predraft(entry.id), latest.get(entry.id))
        groups[entry.page_class].update(counts)
        total.update(counts)
        if missing:
            incomplete[entry.id] = missing
    return AgentReport(
        len(review.pages),
        len(review.pages) - len(incomplete),
        revisions,
        review.manifest.predraft_sha256,
        checks_digest(review.root),
        incomplete,
        _counts(total),
        {name: _counts(counts) for name, counts in sorted(groups.items())},
    )


def _verify_pilot(review: "Review", pilot: Path) -> None:
    """Bind a handoff to the operator's exact frozen selection."""
    raw = pilot.read_bytes()
    if sha256(raw).hexdigest() != review.manifest.pilot_sha256:
        raise ValueError("review bundle names another frozen pilot")
    selection = PilotSelection.model_validate_json(raw)
    expected = {
        page.page_id: (page.pdf_page, page.represents, page.signals.orientation_deg)
        for page in selection.pages
    }
    actual = {
        entry.id: (entry.number, entry.page_class, entry.orientation)
        for entry in review.manifest.pages
    }
    if (
        selection.source_sha256 != review.manifest.source_sha256
        or selection.size != len(actual)
        or expected != actual
    ):
        raise ValueError("review bundle pages or source differ from the frozen pilot")
