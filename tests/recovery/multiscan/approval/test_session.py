"""A scripted approval session: the record, refusals, the agent's verdicts, and staleness."""

import json
import re
import shutil
from collections.abc import Sequence
from pathlib import Path

import pytest

from book_ocr.contracts.scan_approval import AGENT_VERDICTS, ScanApproval
from book_ocr.knowledge_package import read_package, write_package
from book_ocr.recovery.identity.identify import identify_run
from book_ocr.recovery.identity.record import identity_path
from book_ocr.recovery.multiscan.approval.artifacts import (
    AGENT_VERDICTS_JSON,
    approval_dir,
    artifact_paths,
    read_approval,
    validation_path,
)
from book_ocr.recovery.multiscan.approval.prompt import SCALE
from book_ocr.recovery.multiscan.approval.session import SessionOptions, run_session
from book_ocr.recovery.multiscan.approval.summary import approval_status
from book_ocr.recovery.multiscan.constants import PACKAGE_FILENAME
from book_ocr.recovery.review.io import manifest_path
from book_ocr.support.fsutil import sha256_file

Answer = str | list[str]


class Script:
    """Answers questions by a phrase they contain; a list answers successive askings."""

    def __init__(self, answers: dict[str, Answer]) -> None:
        self.answers = {
            key: list(value) if isinstance(value, list) else value for key, value in answers.items()
        }
        self.asked: list[str] = []
        self.said: list[str] = []

    def ask(self, question: str, choices: Sequence[str] = (), default: str = "") -> str:
        self.asked.append(question)
        for phrase, answer in self.answers.items():
            if phrase in question:
                chosen = answer.pop(0) if isinstance(answer, list) else answer
                assert not choices or chosen in choices, (question, chosen)
                return chosen
        return default

    def say(self, line: str) -> None:
        self.said.append(line)


def _quiet(line: str) -> None:
    del line


OPTIONS = SessionOptions(reviewer="tester", sample_size=6, seed=7)
WORN_CITATION = (
    "Example, A. (2019). Spacecraft Handbook: Systems and Operations (2nd ed.). "
    "Orbit House Press. ISBN 9781234567897."
)
APPROVE = {"Accept this finding?": "y", "Does the text match": "match", "Verdict": "approved"}


@pytest.fixture
def run(worn_and_clean: tuple[Path, Path], tmp_path: Path) -> Path:
    """A private copy of the worn run, so each test writes its own approval."""
    copy = tmp_path / "runs" / worn_and_clean[0].name
    shutil.copytree(worn_and_clean[0], copy, symlinks=True)
    return copy


def test_a_scripted_session_writes_a_record_bound_to_the_artifacts(run: Path) -> None:
    script = Script(APPROVE)
    approval = run_session(run, script.ask, script.say, OPTIONS)

    assert approval is not None and approval == read_approval(run)
    assert approval.verdict == "approved" and approval.reviewers == ["tester"]
    assert {"config", "identity", "structure", "quality-manifest", "review-queue"} <= set(
        approval.artifacts
    )
    assert approval.citation == WORN_CITATION
    status = {check.check_id: check.status for check in approval.checks}
    assert status == {
        "identity": "pass",
        "pages-recovered": "pass",
        "review-queue": "warn",
        "vault": "warn",
        "scan-defects": "warn",
        "printed-gaps": "pass",
        "package": "warn",
    }
    # The two low-confidence pages are the worst; the rest are a seeded draw.
    worst = [page.pdf_page for page in approval.sample if page.why == "worst"]
    assert worst == [4, 11] and len(approval.sample) == 6
    assert all(Path(page.text).is_file() and Path(page.image).is_file() for page in approval.sample)
    assert (approval_dir(run) / "approval.md").read_text(encoding="utf-8").isascii()
    assert approval_status(run)[0]


def test_a_citation_the_operator_rejects_blocks_approval(run: Path) -> None:
    script = Script(
        {**APPROVE, "name the book you hold": "n", "Verdict": ["approved", "needs-work"]}
    )
    approval = run_session(run, script.ask, script.say, OPTIONS)

    assert approval is not None and approval.verdict == "needs-work"
    identity = next(check for check in approval.checks if check.check_id == "identity")
    assert (identity.status, identity.accepted) == ("fail", False)
    assert identity.detail.startswith(WORN_CITATION) and "names another book" in identity.detail
    assert any("make identify-scan" in line for line in script.said)
    assert any("Approval needs these failed checks" in line for line in script.said)


def test_the_same_seed_draws_the_same_sample(run: Path) -> None:
    first = run_session(run, Script(APPROVE).ask, _quiet, OPTIONS)
    second = run_session(run, Script(APPROVE).ask, _quiet, OPTIONS)
    assert first is not None and second is not None
    assert first.sample == second.sample and first.sample_digest == second.sample_digest


def test_a_failed_check_blocks_approval_until_accepted_with_a_reason(run: Path) -> None:
    report = run / "vault" / "reading" / "metadata" / "validation.json"
    report.parent.mkdir(parents=True)
    report.write_text(json.dumps({"ok": False, "checks": [{"check": "link"}]}), encoding="utf-8")

    script = Script({**APPROVE, "Accept despite": "n", "Verdict": ["approved", "needs-work"]})
    refused = run_session(run, script.ask, script.say, OPTIONS)
    assert refused is not None and refused.verdict == "needs-work"
    assert any("Approval needs these failed checks" in line for line in script.said)

    script = Script({**APPROVE, "Accept despite": "y", "Why is it acceptable": "known link"})
    approved = run_session(run, script.ask, script.say, OPTIONS)
    assert approved is not None and approved.verdict == "approved"
    vault = next(check for check in approved.checks if check.check_id == "vault")
    assert (vault.status, vault.accepted, vault.override_reason) == ("fail", True, "known link")

    with pytest.raises(ValueError, match="no stated override"):
        ScanApproval.model_validate(
            approved.model_dump()
            | {"checks": [vault.model_dump() | {"accepted": False, "override_reason": ""}]}
        )


def test_an_agent_second_opinion_is_prompted_then_folded_in(run: Path) -> None:
    script = Script({**APPROVE, "second opinion": "claude", "Record a verdict now": "n"})
    assert run_session(run, script.ask, script.say, OPTIONS) is None
    prompt = (approval_dir(run) / "prompt.md").read_text(encoding="utf-8")
    assert prompt.isascii() and "Do not edit any other file." in prompt

    skeleton = json.loads(re.search(r"```json\n(.*?)\n```", prompt, re.DOTALL).group(1))  # type: ignore[union-attr]
    skeleton["reviewer"] = "second-opinion-model 1"
    skeleton["pages"][0] |= {"verdict": "major-errors", "notes": "a digit differs"}
    (approval_dir(run) / AGENT_VERDICTS_JSON).write_text(json.dumps(skeleton), encoding="utf-8")

    script = Script({key: value for key, value in APPROVE.items() if key != "Verdict"})
    approval = run_session(run, script.ask, script.say, OPTIONS)
    assert approval is not None and approval.agent is not None
    assert approval.reviewers == ["tester", "second-opinion-model 1"]
    # A major error in the agent's verdicts makes needs-work the suggested verdict.
    assert approval.verdict == "needs-work"
    assert not any("second opinion" in question for question in script.asked)


def test_an_agent_file_for_another_sample_is_ignored(run: Path) -> None:
    run_session(run, Script(APPROVE).ask, _quiet, OPTIONS)
    stale = {
        "schema_id": "book-ocr.scan-approval-verdicts",
        "schema_version": "1.0.0",
        "kind": "book-ocr-scan-approval-verdicts",
        "reviewer": "model",
        "sample_digest": "0" * 64,
        "pages": [{"pdf_page": 1, "verdict": "match", "notes": ""}],
    }
    (approval_dir(run) / AGENT_VERDICTS_JSON).write_text(json.dumps(stale), encoding="utf-8")

    script = Script(APPROVE)
    approval = run_session(run, script.ask, script.say, OPTIONS)
    assert approval is not None and approval.agent is None
    assert any(line.startswith("Ignoring") for line in script.said)


def test_an_approval_turns_stale_when_an_artifact_changes(run: Path) -> None:
    run_session(run, Script(APPROVE).ask, _quiet, OPTIONS)
    assert approval_status(run) == (True, approval_status(run)[1])

    manifest = manifest_path(run)
    manifest.write_text(manifest.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    holds, sentence = approval_status(run)
    assert not holds and sentence.endswith("stale: changed since then: quality-manifest")


def test_approval_binds_the_package_and_identity_present_during_review(run: Path) -> None:
    path = write_package(run, run.parent / PACKAGE_FILENAME, "local-only").path
    assert read_package(path).manifest.identity is not None
    package_digest = sha256_file(path)
    identity = identity_path(run)
    identity_digest = sha256_file(identity)
    script = Script(APPROVE)

    def ask(question: str, choices: Sequence[str] = (), default: str = "") -> str:
        if question == "Verdict":
            path.unlink()
            identity.write_bytes(identity.read_bytes() + b"\n")
        return script.ask(question, choices, default)

    approval = run_session(run, ask, script.say, OPTIONS)

    assert approval is not None and approval.verdict == "approved"
    assert approval.artifacts["identity"] == identity_digest
    assert approval.artifacts["package"] == package_digest
    holds, detail = approval_status(run)
    assert not holds and detail.endswith("stale: changed since then: identity, package")


def test_the_prompt_scale_names_every_agent_verdict() -> None:
    assert tuple(name for name, _ in SCALE) == AGENT_VERDICTS


def test_the_vault_check_reads_the_vault_named_by_the_citation(run: Path) -> None:
    """Render's default vault is `vault/<citation folder>/`; another folder there also counts."""
    other = run / "vault" / "chosen-name" / "metadata" / "validation.json"
    identity = identify_run(run).identity
    named = run / "vault" / identity.folder_name / "metadata" / "validation.json"
    other.parent.mkdir(parents=True)
    other.write_text(json.dumps({"ok": False, "checks": [{"check": "link"}]}), encoding="utf-8")
    assert validation_path(run) == other
    named.parent.mkdir(parents=True)
    named.write_text(json.dumps({"ok": True}), encoding="utf-8")
    assert validation_path(run) == named
    session = run_session(run, Script(APPROVE).ask, _quiet, OPTIONS)
    assert session is not None
    vault = next(check for check in session.checks if check.check_id == "vault")
    assert vault.status == "pass"


def test_a_vault_written_directly_in_the_vault_folder_is_not_found(run: Path) -> None:
    """Only `vault/<folder>/` holds a vault, before and after the run is cited."""
    flat = run / "vault" / "metadata" / "validation.json"
    flat.parent.mkdir(parents=True)
    flat.write_text(json.dumps({"ok": True}), encoding="utf-8")
    assert validation_path(run) is None
    identify_run(run)
    assert validation_path(run) is None
    assert "vault-validation" not in artifact_paths(run)


def test_agent_only_never_asks_or_invents_operator_answers(run: Path) -> None:
    opts = SessionOptions(reviewer="", sample_size=3, seed=7, agent_only=True)
    script = Script({})
    assert run_session(run, script.ask, _quiet, opts) is None
    prompt = (approval_dir(run) / "prompt.md").read_text()
    proposal = json.loads(prompt.split("```json")[1].split("```")[0])
    path = approval_dir(run) / AGENT_VERDICTS_JSON
    proposal["reviewer"] = "Sample checker"
    path.write_text(json.dumps(proposal))
    verdict = run_session(run, script.ask, _quiet, opts)
    assert verdict and verdict.verdict == "needs-work"
    assert not verdict.answers and verdict.reviewers == ["Sample checker"]
    assert not script.asked
    proposal["pages"][1] = proposal["pages"][0]
    path.write_text(json.dumps(proposal))
    with pytest.raises(ValueError, match="exactly once"):
        run_session(run, script.ask, _quiet, opts)
    proposal["sample_digest"] = "0" * 64
    path.write_text(json.dumps(proposal))
    assert run_session(run, script.ask, _quiet, opts) is None
    assert read_approval(run) == verdict


def test_agent_approval_requires_images_and_respects_a_hold(
    run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import replace

    from book_ocr.recovery.multiscan.approval import session

    monkeypatch.setattr(session, "compute_checks", lambda *_: [("vault", "Vault", "pass", "OK")])
    opts = SessionOptions(reviewer="", sample_size=3, seed=7, agent_only=True)
    script = Script({})
    assert run_session(run, script.ask, _quiet, opts) is None
    prompt = (approval_dir(run) / "prompt.md").read_text()
    proposal = json.loads(prompt.split("```json")[1].split("```")[0])
    proposal["reviewer"] = "Visual checker"
    for page in proposal["pages"]:
        page["verdict"] = "match"
    (approval_dir(run) / AGENT_VERDICTS_JSON).write_text(json.dumps(proposal))
    clean = run_session(run, script.ask, _quiet, opts)
    assert clean and clean.verdict == "approved"
    held = run_session(run, script.ask, _quiet, replace(opts, hold="Unresolved elsewhere"))
    assert held and held.verdict == "needs-work" and not script.asked
    Path(clean.sample[0].image).unlink()
    assert not approval_status(run)[0]
    with pytest.raises(ValueError, match="missing sampled"):
        run_session(run, script.ask, _quiet, opts)
