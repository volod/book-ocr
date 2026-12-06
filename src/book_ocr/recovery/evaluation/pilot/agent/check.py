"""The agent's field-by-field check of the pre-draft, kept beside it and never over it.

Each page's checks are append-only files under ``agent-check/<page>/``; the latest is current. A
check holds the pre-draft page with the agent's corrections and one verdict per item field that
applies. The reviewer's draft starts from the checked page, and the reviewer's revisions stay in
``history/``, so the pre-draft, every check, and every revision are recoverable on their own.
"""

from collections.abc import Iterator
from hashlib import sha256
from pathlib import Path
from typing import Any, Final

from book_ocr.contracts.pilot_review import CheckField, FieldVerdict, PilotAgentCheck
from book_ocr.recovery.evaluation.metrics.formulas.fidelity import latex_parses
from book_ocr.recovery.evaluation.metrics.reference.flow import (
    RefFlowItem,
    RefFlowPage,
    is_flow_page,
)
from book_ocr.recovery.evaluation.pilot.agent.edits import (
    FieldKey,
    changed_fields,
    unaccounted_order,
)
from book_ocr.recovery.pipeline.cache import digest_json
from book_ocr.recovery.pipeline.source import sha256_file

AGENT_CHECK_DIRNAME: Final = "agent-check"
_TEXT_FREE: Final = frozenset({"formula", "table", "figure", "marker"})


def applicable_fields(item: dict[str, Any]) -> list[CheckField]:
    """The fields a check gives a verdict on for one version 2 item."""
    kind = item["kind"]
    blocks = item["blocks"]
    fields: list[CheckField] = ["flow"]
    if kind not in _TEXT_FREE or any(block["kind"] == "caption" for block in blocks):
        fields.append("text")
    if kind == "formula":
        fields.append("latex")
    if kind == "table":
        fields.append("table")
    if kind == "figure":
        fields.extend(("figure_box", "caption_link"))
    return fields


def required_verdicts(
    page: dict[str, Any], predraft: dict[str, Any] | None = None
) -> list[tuple[str | None, CheckField]]:
    """Every (item, field) a complete check of ``page`` covers, the printed page included."""
    keys: list[tuple[str | None, CheckField]] = [(None, "printed_page")]
    for item in page["items"]:
        keys.extend((item["item_id"], field) for field in applicable_fields(item))
    if predraft is not None:
        keys.extend((item_id, "flow") for item_id in retired_items(page, predraft))
    return keys


def retired_items(page: dict[str, Any], predraft: dict[str, Any]) -> list[str]:
    """Source item IDs that a join or removal retired."""
    remaining = {item["item_id"] for item in page["items"]}
    return [item["item_id"] for item in predraft["items"] if item["item_id"] not in remaining]


def missing_verdicts(check: PilotAgentCheck, predraft: dict[str, Any]) -> list[str]:
    """The item fields the check has not given a verdict on yet, as ``item:field``."""
    given = {(verdict.item_id, verdict.field) for verdict in check.verdicts}
    return [
        f"{item or 'page'}:{field}"
        for item, field in required_verdicts(check.page, predraft)
        if (item, field) not in given
    ]


def validate_check(check: PilotAgentCheck, predraft: Path) -> None:
    """Refuse a check of another draft, a non-flow page, or a verdict on no applicable field."""
    raw = predraft.read_bytes()
    if sha256(raw).hexdigest() != check.predraft_sha256:
        raise ValueError(f"{check.page_id} agent check names another pre-draft")
    if not is_flow_page(check.page):
        raise ValueError(f"{check.page_id} agent check page is not a version 2 reference page")
    page = RefFlowPage.model_validate(check.page)
    original = RefFlowPage.model_validate_json(raw)
    allowed = set(required_verdicts(check.page, original.model_dump(mode="json")))
    formulas = {item.item_id: item for item in page.items if item.kind == "formula"}
    for verdict in check.verdicts:
        if (verdict.item_id, verdict.field) not in allowed:
            raise ValueError(
                f"{check.page_id} verdict {verdict.item_id}:{verdict.field} names no applicable field"
            )
        _check_evidence(verdict, page)
        if verdict.field == "latex" and verdict.verdict != "unsure":
            _check_latex(check.page_id, formulas[verdict.item_id or ""])
    _check_edits(check, original, page, allowed)


def _check_edits(
    check: PilotAgentCheck,
    original: RefFlowPage,
    page: RefFlowPage,
    allowed: set[FieldKey],
) -> None:
    corrected = {(v.item_id, v.field) for v in check.verdicts if v.verdict == "corrected"}
    missing = (set(changed_fields(original, page)) & allowed) - corrected
    if missing:
        keys = ", ".join(sorted(f"{item or 'page'}:{field}" for item, field in missing))
        raise ValueError(f"{check.page_id} edits need evidence-backed corrections: {keys}")
    if unaccounted_order(original, page, corrected):
        raise ValueError(f"{check.page_id} reordered items need evidence-backed flow corrections")


def _check_latex(page_id: str, item: RefFlowItem) -> None:
    formula = next(block for block in item.blocks if block.kind == "formula")
    if not latex_parses(formula.latex or ""):
        raise ValueError(f"{page_id} {item.item_id} checked LaTeX does not parse")


def _check_evidence(verdict: FieldVerdict, page: RefFlowPage) -> None:
    box = verdict.evidence
    if box is None:
        return
    if not (0 <= box.x0 < box.x1 <= page.width and 0 <= box.y0 < box.y1 <= page.height):
        raise ValueError(f"{verdict.item_id}:{verdict.field} evidence lies outside the scan")


def check_revisions(root: Path, page: str) -> list[int]:
    """Saved check numbers of ``page``, oldest first."""
    directory = root / AGENT_CHECK_DIRNAME / page
    return sorted(int(path.stem) for path in directory.glob("*.json") if path.stem.isdecimal())


def check_path(root: Path, page: str, revision: int) -> Path:
    return root / AGENT_CHECK_DIRNAME / page / f"{revision:06}.json"


def read_check(root: Path, page: str, revision: int) -> PilotAgentCheck:
    return PilotAgentCheck.model_validate_json(check_path(root, page, revision).read_bytes())


def latest_check(root: Path, page: str) -> tuple[int, PilotAgentCheck] | None:
    revisions = check_revisions(root, page)
    if not revisions:
        return None
    return revisions[-1], read_check(root, page, revisions[-1])


def checks_digest(root: Path) -> str | None:
    """Hash of every agent-check file by its path, or None when the agent recorded none."""
    files = dict(_check_files(root))
    return digest_json(files) if files else None


def _check_files(root: Path) -> Iterator[tuple[str, str]]:
    directory = root / AGENT_CHECK_DIRNAME
    for path in sorted(directory.glob("*/*.json")):
        yield path.relative_to(directory).as_posix(), sha256_file(path)
