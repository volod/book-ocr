"""The prompt an operator may hand to Claude Code or another model that reads page images.

It lists each candidate page's image and recovered text, the values found so far, and the exact
`identity/agent-proposal.json` to write, with the candidate digest it must carry. book-ocr sends
it nowhere: handing it to an agent is the operator's act.
"""

import json
from pathlib import Path

from book_ocr.contracts.identity import DocumentIdentity, FieldValue
from book_ocr.contracts.identity_proposal import PROPOSAL_SCHEMA_ID, PROPOSAL_SCHEMA_VERSION
from book_ocr.recovery.identity.assist.candidates import CandidateSet
from book_ocr.recovery.identity.assist.judge import proposal_path
from book_ocr.recovery.identity.constants import IDENTITY_DIRNAME, PROMPT_FILENAME
from book_ocr.support.fsutil import atomic_write_text

_NOTHING = "-"


def prompt_path(run_dir: Path) -> Path:
    return run_dir / IDENTITY_DIRNAME / PROMPT_FILENAME


def write_prompt(
    run_dir: Path, label: str, identity: DocumentIdentity, candidates: CandidateSet
) -> Path:
    """Write `identity/prompt.md` for the candidate set and return its path."""
    target = proposal_path(run_dir.resolve())
    lines = [
        f"# Identify the book scanned in `{label}`",
        "",
        "You are reading the front matter and back cover of a scanned book to find its",
        "bibliographic fields. For each candidate page below, open the page image. Its",
        "recovered text is beside it; OCR may have misread it or missed it, so read the image",
        "itself. Copy each value exactly as the page prints it, in the page's own script. Do",
        "not translate, correct, complete, or guess, and do not use what you know about the",
        "book from elsewhere. Leave a field null when no candidate page prints it.",
        "",
        "## Fields",
        "",
        "- `title`, `subtitle`: from the title page, as printed.",
        "- `creators`: each author, editor, or organization, as printed, with `role`",
        "  `author`, `editor`, or `organization`.",
        "- `edition`: the edition statement as printed (`Second edition`).",
        "- `year`: the copyright year, else the publication year.",
        "- `publisher`: the publisher's name as printed.",
        "- `isbn`: the ISBN of this book as printed on the copyright page or the back cover.",
        "",
        "Every value names `pdf_page`, one of the candidate pages, and `quote`, the line of",
        "that page that prints it.",
        "",
        "## Found so far",
        "",
        "| Field | Value | Source | PDF page |",
        "| --- | --- | --- | --- |",
        *_found(identity),
        "",
        "## Candidate pages",
        "",
        "| PDF page | Printed page | Page image | Recovered text |",
        "| --- | --- | --- | --- |",
        *[
            f"| {page.pdf_page} | {page.printed or _NOTHING} | "
            f"{f'`{page.image}`' if page.image else '(no image rendered)'} | `{page.text_file}` |"
            for page in candidates.pages
        ],
        "",
        f"Write exactly one JSON file, `{target}`, in this shape. Keep `candidate_digest` as",
        "it is: it names the pages above.",
        "",
        "```json",
        json.dumps(_skeleton(candidates.digest), indent=2, ensure_ascii=False),
        "```",
        "",
        "Name yourself in `reviewer` (your model and version). Do not edit any other file.",
        "",
    ]
    path = prompt_path(run_dir)
    atomic_write_text(path, "\n".join(lines))
    return path


def _found(identity: DocumentIdentity) -> list[str]:
    bib = identity.bibliographic
    rows: list[tuple[str, FieldValue | None]] = [("title", bib.title), ("subtitle", bib.subtitle)]
    out = [_row(name, value) for name, value in rows]
    for creator in bib.creators:
        page = creator.evidence[0].pdf_page if creator.evidence else None
        out.append(
            f"| creators | {creator.name} ({creator.role}) | {creator.provenance} | "
            f"{page or _NOTHING} |"
        )
    if not bib.creators:
        out.append(f"| creators | {_NOTHING} | {_NOTHING} | {_NOTHING} |")
    primary = next((isbn for isbn in bib.isbns if isbn.normalized == bib.primary_isbn), None)
    for name, value in (
        ("edition", bib.edition),
        ("year", bib.year),
        ("publisher", bib.publisher),
        ("isbn", primary),
    ):
        out.append(_row(name, value))
    return out


def _row(name: str, value: FieldValue | None) -> str:
    if value is None:
        return f"| {name} | {_NOTHING} | {_NOTHING} | {_NOTHING} |"
    page = value.evidence[0].pdf_page if value.evidence else None
    return f"| {name} | {value.value} | {value.provenance} | {page or _NOTHING} |"


def _skeleton(digest: str) -> dict[str, object]:
    def value() -> dict[str, object]:
        return {"value": "<as printed>", "pdf_page": 0, "quote": "<the line that prints it>"}

    return {
        "schema_id": PROPOSAL_SCHEMA_ID,
        "schema_version": PROPOSAL_SCHEMA_VERSION,
        "kind": "book-ocr-identity-proposal",
        "reviewer": "<model and version>",
        "candidate_digest": digest,
        "title": value(),
        "subtitle": None,
        "creators": [{"name": "<as printed>", "role": "author", "pdf_page": 0, "quote": ""}],
        "edition": None,
        "year": value(),
        "publisher": None,
        "isbn": None,
        "notes": "",
    }
