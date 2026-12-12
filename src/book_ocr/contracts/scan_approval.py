"""The approval of one recovered result: a verdict bound to the artifacts it judged.

An assisted approval computes checks from the result, draws a seeded page sample, and records
the operator's answers, any agent's page verdicts, and a verdict, with the digest of every
artifact present when it was decided. It names the citation of the book it judged. Paths in
these records are host-local: the records stay beside the run.
"""

from typing import Final, Literal, Self

from pydantic import Field, model_validator

from book_ocr.contracts.base import ArtifactContract, StrictRow

APPROVAL_SCHEMA_ID: Final = "book-ocr.scan-approval"
AGENT_VERDICTS_SCHEMA_ID: Final = "book-ocr.scan-approval-verdicts"
APPROVAL_SCHEMA_VERSION: Final = "1.0.0"
_SHA = r"^[0-9a-f]{64}$"

CheckStatus = Literal["pass", "warn", "fail"]
SampleReason = Literal["worst", "disagreed", "random"]
OperatorAnswer = Literal["match", "mismatch", "skipped"]
AgentVerdict = Literal["match", "minor-errors", "major-errors", "missing-content", "wrong-page"]
AGENT_VERDICTS: tuple[AgentVerdict, ...] = (
    "match",
    "minor-errors",
    "major-errors",
    "missing-content",
    "wrong-page",
)
ApprovalVerdict = Literal["approved", "needs-work", "rejected"]
APPROVAL_VERDICTS: tuple[ApprovalVerdict, ...] = ("approved", "needs-work", "rejected")


class ApprovalCheck(StrictRow):
    """One computed check and how the operator took it."""

    check_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    status: CheckStatus
    detail: str = Field(min_length=1)
    accepted: bool
    override_reason: str = ""


class SamplePage(StrictRow):
    """One page drawn for verification, with the files a reviewer compares."""

    pdf_page: int = Field(ge=1)
    printed: str | None = None
    why: SampleReason
    image: str = Field(min_length=1)
    text: str = Field(min_length=1)


class PageAnswer(StrictRow):
    """The operator's answer for one sampled page."""

    pdf_page: int = Field(ge=1)
    answer: OperatorAnswer
    note: str = ""


class PageVerdict(StrictRow):
    """An agent's verdict for one sampled page."""

    pdf_page: int = Field(ge=1)
    verdict: AgentVerdict
    notes: str = ""


class ApprovalVerdicts(ArtifactContract):
    """`approval/agent-verdicts.json`: what an agent or second-opinion model found on the sample."""

    schema_id: Literal["book-ocr.scan-approval-verdicts"]
    schema_version: Literal["1.0.0"]
    kind: Literal["book-ocr-scan-approval-verdicts"]
    reviewer: str = Field(min_length=1)
    sample_digest: str = Field(pattern=_SHA)
    pages: list[PageVerdict] = Field(min_length=1)


class ScanApproval(ArtifactContract):
    """`approval/approval.json`: a verdict on one result, bound to the artifacts it judged."""

    schema_id: Literal["book-ocr.scan-approval"]
    schema_version: Literal["1.0.0"]
    kind: Literal["book-ocr-scan-approval"]
    run_id: str = Field(min_length=1)
    source_sha256: str = Field(pattern=_SHA)
    citation: str = Field(min_length=1)
    artifacts: dict[str, str] = Field(min_length=1)
    checks: list[ApprovalCheck] = Field(min_length=1)
    seed: int
    sample_digest: str = Field(pattern=_SHA)
    sample: list[SamplePage] = Field(default_factory=list)
    answers: list[PageAnswer] = Field(default_factory=list)
    agent: ApprovalVerdicts | None = None
    reviewers: list[str] = Field(min_length=1)
    verdict: ApprovalVerdict
    reason: str = ""
    decided_at: str = Field(min_length=1)

    @model_validator(mode="after")
    def _approval_needs_accepted_checks(self) -> Self:
        if self.verdict != "approved":
            return self
        for check in self.checks:
            if check.status == "fail" and not (check.accepted and check.override_reason.strip()):
                raise ValueError(f"check {check.check_id} failed and has no stated override")
        return self
