"""Page revisions, agent checks, scan-bound human acceptances, and immutable score inputs."""

import fcntl
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import Field

from book_ocr.contracts.base import StrictRow
from book_ocr.contracts.pilot_review import (
    PILOT_PAGE_REVISION,
    PILOT_REVIEW_VERSION,
    PilotAgentCheck,
    PilotPageRevision,
    PilotReviewManifest,
)
from book_ocr.recovery.evaluation.metrics.reference.flow import RefFlowPage, is_flow_page
from book_ocr.recovery.evaluation.metrics.reference.transcription import (
    digest_pages,
    parse_reference_page,
    require_formulas,
)
from book_ocr.recovery.evaluation.pilot.agent.check import (
    check_path,
    check_revisions,
    latest_check,
    missing_verdicts,
    read_check,
    retired_items,
    validate_check,
)
from book_ocr.recovery.evaluation.pilot.agent.report import AgentReport, verify
from book_ocr.recovery.evaluation.pilot.prepare import write_json
from book_ocr.recovery.evaluation.pilot.publish import publish_reference
from book_ocr.recovery.pipeline.source import sha256_file

AGENT_VERSION = "agent"


class SaveRequest(StrictRow):
    page: dict[str, Any]
    reviewer: str
    accept: bool
    base: int = Field(ge=0)


class StaleRevision(ValueError):
    """Another reviewer saved a newer revision before this edit arrived."""


class Review:
    """The latest revision is authoritative. Previous revisions stay available for restore.

    Before the reviewer's first save, the draft is the latest agent check's page when the agent
    recorded one, and the pre-draft otherwise.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        self.manifest = PilotReviewManifest.model_validate_json((root / "review.json").read_bytes())
        self.pages = {p.id: p for p in self.manifest.pages}

    def scan(self, page: str) -> Path:
        return self.root / "scans" / f"{self.pages[page].id}.png"

    def predraft_path(self, page: str) -> Path:
        return self.root / "predraft" / "pages" / f"{self.pages[page].id}.json"

    def _history(self, page: str) -> Path:
        return self.root / "history" / self.pages[page].id

    def revisions(self, page: str) -> list[int]:
        paths = self._history(page).glob("*.json")
        return [0, *sorted(int(p.stem) for p in paths if p.stem.isdecimal())]

    def revision(self, page: str, version: int) -> PilotPageRevision:
        if version == 0:
            return PilotPageRevision(
                schema_id=PILOT_PAGE_REVISION,
                schema_version=PILOT_REVIEW_VERSION,
                page=self._starting_page(page),
                reviewer="",
                accepted=False,
                saved_at=None,
            )
        path = self._history(page) / f"{version:06}.json"
        return PilotPageRevision.model_validate_json(path.read_bytes())

    def predraft(self, page: str) -> dict[str, Any]:
        return dict(json.loads(self.predraft_path(page).read_bytes()))

    def _starting_page(self, page: str) -> dict[str, Any]:
        found = latest_check(self.root, self.pages[page].id)
        return dict(found[1].page) if found is not None else self.predraft(page)

    def status(self) -> list[dict[str, Any]]:
        """Progress without loading page images or disagreements."""
        rows = []
        for entry in self.manifest.pages:
            version = self.revisions(entry.id)[-1]
            found = latest_check(self.root, entry.id)
            rows.append(
                {
                    **entry.model_dump(mode="json", exclude={"scan_sha256", "notes"}),
                    "version": version,
                    "accepted": version > 0 and self.revision(entry.id, version).accepted,
                    "agent_check": found[0] if found is not None else None,
                    "unchecked": (
                        len(missing_verdicts(found[1], self.predraft(entry.id)))
                        if found is not None
                        else None
                    ),
                }
            )
        return rows

    def worksheet(self, page: str) -> dict[str, Any]:
        versions = self.revisions(page)
        version = versions[-1]
        found = latest_check(self.root, self.pages[page].id)
        return {
            "version": version,
            "versions": versions,
            **self.revision(page, version).model_dump(mode="json"),
            "flags": [note.model_dump(mode="json") for note in self.pages[page].notes],
            "agent": _agent_summary(*found, self.predraft(page)) if found is not None else None,
        }

    def earlier_page(self, page: str, version: int | str) -> dict[str, Any]:
        """A saved revision, ``0`` for the pre-draft, or ``agent`` for the latest agent check."""
        if version == AGENT_VERSION:
            found = latest_check(self.root, self.pages[page].id)
            if found is None:
                raise FileNotFoundError(f"{page} has no agent check")
            return dict(found[1].page)
        if version == 0:
            return self.predraft(page)
        return self.revision(page, int(version)).page

    def record_check(self, check: PilotAgentCheck) -> int:
        """Append the agent's check of one page. The pre-draft and the reviewer's revisions stay."""
        page = check.page_id
        if page not in self.pages:
            raise KeyError(page)
        with self._lock():
            self.validate_agent_check(check)
            number = (check_revisions(self.root, page) or [0])[-1] + 1
            write_json(check_path(self.root, page, number), check.model_dump(mode="json"))
        return number

    def validate_agent_check(self, check: PilotAgentCheck) -> None:
        validate_check(check, self.predraft_path(check.page_id))
        self.accepted_page(check.page_id, check.page, require_latex=False)

    def verify_agent_checks(self, pilot: Path | None = None) -> AgentReport:
        with self._lock():
            return verify(self, pilot)

    def agent_check(self, page: str, revision: int) -> PilotAgentCheck:
        return read_check(self.root, self.pages[page].id, revision)

    @contextmanager
    def _lock(self) -> Iterator[None]:
        with (self.root / ".write.lock").open("ab") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield

    def save(self, page: str, request: SaveRequest) -> int:
        """Write one complete revision. An edited page needs human acceptance again."""
        with self._lock():
            latest = self.revisions(page)[-1]
            if latest != request.base:
                raise StaleRevision("A newer revision exists. Reload before saving this page.")
            reviewer = request.reviewer.strip()
            content = request.page
            if request.accept:
                if not reviewer:
                    raise ValueError("enter a reviewer name before accepting a page")
                content = self.accepted_page(page, content)
            revision = PilotPageRevision(
                schema_id=PILOT_PAGE_REVISION,
                schema_version=PILOT_REVIEW_VERSION,
                page=content,
                reviewer=reviewer,
                accepted=request.accept,
                saved_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
            write_json(self._history(page) / f"{latest + 1:06}.json", revision.model_dump())
            return latest + 1

    def accepted_page(
        self, page: str, raw: dict[str, Any], *, require_latex: bool = True
    ) -> dict[str, Any]:
        """The page as it is published: validated, in its own format, on the frozen scan."""
        entry = self.pages[page]
        if sha256_file(self.scan(page)) != entry.scan_sha256:
            raise ValueError(f"{page} scan checksum changed")
        original = self.predraft(page)
        draft = parse_reference_page(raw)
        if (draft.pdf_page, draft.page_class) != (entry.number, entry.page_class):
            raise ValueError(f"{page} PDF page and class must match the frozen pilot")
        if (draft.width, draft.height) != (original["width"], original["height"]):
            raise ValueError(f"{page} coordinates must use the original scan dimensions")
        if require_latex:
            require_formulas([draft])
        if is_flow_page(raw):
            return RefFlowPage.model_validate(raw).model_dump(mode="json")
        return draft.model_dump(mode="json", exclude={"flow"})

    def verify_predraft(self) -> None:
        if digest_pages(self.root / "predraft" / "pages") != self.manifest.predraft_sha256:
            raise ValueError("unedited pre-draft checksum changed")

    def finalize(self) -> Path:
        """Publish all accepted pages with a metadata-only record that can travel separately."""
        with self._lock():
            missing = [row["id"] for row in self.status() if not row["accepted"]]
            if missing:
                raise ValueError(f"awaiting acceptance for {', '.join(missing)}")
            self.verify_predraft()
            for entry in self.manifest.pages:
                found = latest_check(self.root, entry.id)
                if found is not None:
                    validate_check(found[1], self.predraft_path(entry.id))
            return publish_reference(self)


def _agent_summary(
    revision: int, check: PilotAgentCheck, predraft: dict[str, Any]
) -> dict[str, Any]:
    return {
        "revision": revision,
        "checker": check.checker,
        "checked_at": check.checked_at,
        "verdicts": [verdict.model_dump(mode="json") for verdict in check.verdicts],
        "missing": missing_verdicts(check, predraft),
        "retired": retired_items(check.page, predraft),
    }
