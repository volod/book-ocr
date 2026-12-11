"""A synthetic run whose recovered front matter lacks fields, proposals, and scripted answers."""

import json
import shutil
from collections.abc import Sequence
from pathlib import Path

from book_ocr.contracts.identity_proposal import IdentityProposal, ProposedCreator, ProposedValue
from book_ocr.recovery.identity.assist.judge import proposal_path
from book_ocr.testing.identity_book import latin_book, layout, recover_book

# The title page's names and subtitle were not recovered, and the copyright page names the
# authors in a line that is no catalog record, so the rules find no creator and no subtitle.
GAPPED = latin_book(
    subtitle="", creators=(), editors_label="", record="Text by Ada Example and Ben Sample."
)
BOOKS = {1: GAPPED}
COPYRIGHT_PAGE = 2
BODY_PAGE = 20


def build_gapped(root: Path) -> Path:
    return recover_book(root, "gapped", BOOKS, 1, layout(GAPPED))


def copy_run(built: Path, root: Path) -> Path:
    """A private copy of a built run, so a test may change it."""
    target = root / "gapped" / "runs" / built.name
    shutil.copytree(built.parent.parent, root / "gapped", symlinks=True)
    return target


def value(text: str, page: int, quote: str = "") -> ProposedValue:
    return ProposedValue(value=text, pdf_page=page, quote=quote)


def proposal(digest: str, **fields: object) -> IdentityProposal:
    return IdentityProposal.model_validate(
        {"reviewer": "planted-agent 1", "candidate_digest": digest, **fields}
    )


def authors(page: int = COPYRIGHT_PAGE) -> list[ProposedCreator]:
    return [
        ProposedCreator(name="Ada Example", role="author", pdf_page=page),
        ProposedCreator(name="Ben Sample", role="author", pdf_page=page),
    ]


def write_proposal(run: Path, found: IdentityProposal) -> Path:
    path = proposal_path(run)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(found.model_dump(mode="json"), indent=2), encoding="utf-8")
    return path


class Script:
    """Answers each question in turn, checking that it is the question the test expects."""

    def __init__(self, *steps: tuple[str, str]) -> None:
        self.steps = list(steps)
        self.said: list[str] = []

    def ask(self, question: str, choices: Sequence[str] = (), default: str = "") -> str:
        assert self.steps, f"unexpected question: {question}"
        expected, answer = self.steps.pop(0)
        assert expected in question, f"asked {question!r}, expected {expected!r}"
        assert not choices or answer in choices, f"{answer!r} is not one of {choices}"
        return answer or default

    def say(self, text: str) -> None:
        self.said.append(text)

    def done(self) -> bool:
        return not self.steps
