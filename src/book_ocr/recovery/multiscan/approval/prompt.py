"""The prompt an operator may hand to Claude Code or a second-opinion model.

The prompt names the sampled page images and recovered text files, the verdict scale, and the
JSON file to write. book-ocr sends it nowhere: handing it to an agent is the operator's act.
"""

import json
from pathlib import Path

from book_ocr.contracts.scan_approval import (
    AGENT_VERDICTS_SCHEMA_ID,
    APPROVAL_SCHEMA_VERSION,
    SamplePage,
)
from book_ocr.recovery.multiscan.approval.artifacts import (
    AGENT_VERDICTS_JSON,
    PROMPT_FILENAME,
    approval_dir,
)
from book_ocr.support.fsutil import atomic_write_text

# One entry per AgentVerdict, in its order; a test pins the two together.
SCALE = (
    ("match", "the text says what the page says; spacing, hyphenation, and line breaks aside"),
    ("minor-errors", "a few misread letters or words that change no meaning, number, or symbol"),
    (
        "major-errors",
        "a wrong digit, sign, decimal point, unit, symbol, or word that changes the meaning, or garbled text",
    ),
    ("missing-content", "a paragraph, heading, caption, table, or formula on the page is absent"),
    ("wrong-page", "the text belongs to another page"),
)


def write_prompt(run_dir: Path, label: str, sample: list[SamplePage], digest: str) -> Path:
    """Write `approval/prompt.md` for the sample and return its path."""
    target = approval_dir(run_dir) / AGENT_VERDICTS_JSON
    lines = [
        f"# Check the recovered text of `{label}` against its scanned pages",
        "",
        "You are checking a book transcription recovered by OCR from a scanned PDF. For each",
        "page below, open the page image and the recovered text file and compare them. Read",
        "the image itself; do not assume the text is right. Body text, headings, captions,",
        "tables, and formulas all count. Running headers and page numbers do not.",
        "",
        "Pick one verdict per page:",
        "",
        *[f"- `{name}`: {meaning}." for name, meaning in SCALE],
        "",
        "| PDF page | Printed page | Why sampled | Page image | Recovered text |",
        "| --- | --- | --- | --- | --- |",
        *[
            f"| {page.pdf_page} | {page.printed or '-'} | {page.why} | `{page.image}` | `{page.text}` |"
            for page in sample
        ],
        "",
        f"Write exactly one JSON file, `{target}`, in this shape, with one entry per page",
        "above and a short note for every verdict other than `match`:",
        "",
        "```json",
        json.dumps(_skeleton(sample, digest), indent=2),
        "```",
        "",
        "Name yourself in `reviewer` (your model and version). Do not edit any other file.",
        "",
    ]
    path = approval_dir(run_dir) / PROMPT_FILENAME
    atomic_write_text(path, "\n".join(lines))
    return path


def _skeleton(sample: list[SamplePage], digest: str) -> dict[str, object]:
    return {
        "schema_id": AGENT_VERDICTS_SCHEMA_ID,
        "schema_version": APPROVAL_SCHEMA_VERSION,
        "kind": "book-ocr-scan-approval-verdicts",
        "reviewer": "<model and version>",
        "sample_digest": digest,
        "pages": [{"pdf_page": page.pdf_page, "verdict": "match", "notes": ""} for page in sample],
    }
