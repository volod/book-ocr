"""The optional local model: it proposes the fields the rules left empty, from page text.

The model answers one JSON object for the candidate pages' text. A proposed value is kept only
when the page it cites holds it after normalization. The reply is cached in the run under a
key of the model's digest, the prompt version, and the input text, so a rerun reads the cache
and never calls the model again.
"""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from book_ocr.contracts.identity import Creator, FieldValue, RejectedCandidate
from book_ocr.recovery.identity.constants import IDENTITY_DIRNAME
from book_ocr.recovery.identity.fields.dates import edition_number, plausible_year
from book_ocr.recovery.identity.fields.isbn import to_isbn13
from book_ocr.recovery.identity.fields.names import split_name
from book_ocr.recovery.identity.fields.pages import FieldPage
from book_ocr.recovery.identity.words import words
from book_ocr.recovery.pipeline.constants import METADATA_DIRNAME

PROMPT_VERSION = "identity-fields-1"
MAX_INPUT_CHARS = 16000
SCALAR_FIELDS = ("title", "subtitle", "edition", "year", "publisher", "isbn")
_PROMPT = """Read the front matter of one book. Copy each field exactly as a page prints it.
Do not translate, correct, complete, or guess. Leave a field null when no page prints it.
For each value give the PDF page number that prints it.
Return one JSON object and no other text, in this shape:
{"title":{"value":"","page":0},"subtitle":null,"creators":[{"name":"","role":"author","page":0}],
 "edition":null,"year":null,"publisher":null,"isbn":null}
role is author, editor, or organization.

"""


class FieldModel(Protocol):
    """A local model that answers one prompt with text."""

    def digest(self) -> str: ...

    def answer(self, prompt: str) -> str: ...


@dataclass(frozen=True, slots=True)
class ModelFields:
    """The verified values a model proposed, the refused ones, and the cache key it used."""

    values: dict[str, FieldValue] = field(default_factory=dict)
    creators: list[Creator] = field(default_factory=list)
    rejected: list[RejectedCandidate] = field(default_factory=list)
    cache_key: str = ""


def model_fields(run_dir: Path, pages: list[FieldPage], model: FieldModel) -> ModelFields:
    """Ask the model once (or read its cached answer) and keep what the pages confirm."""
    prompt = _PROMPT + _page_text(pages)
    key = hashlib.sha256(f"{model.digest()}\n{PROMPT_VERSION}\n{prompt}".encode()).hexdigest()
    cache = run_dir / METADATA_DIRNAME / IDENTITY_DIRNAME / f"model-{key[:16]}.json"
    if cache.is_file():
        reply = json.loads(cache.read_text(encoding="utf-8"))["reply"]
    else:
        reply = model.answer(prompt)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"key": key, "reply": reply}, indent=2) + "\n", "utf-8")
    payload = _object(reply)
    by_page = {page.pdf_page: page for page in pages}
    found = ModelFields(cache_key=key)
    for name in SCALAR_FIELDS:
        _scalar(found, name, payload.get(name), by_page)
    creators = payload.get("creators")
    for item in creators if isinstance(creators, list) else []:
        _creator(found, item, by_page)
    return found


def _scalar(found: ModelFields, name: str, item: object, pages: dict[int, FieldPage]) -> None:
    value, page = _value_page(item)
    if not value:
        return
    holder = pages.get(page) if page is not None else None
    normalized = normalized_value(name, value)
    if holder is None or normalized is None or not holds(holder, value):
        found.rejected.append(
            RejectedCandidate(
                field=name,  # type: ignore[arg-type]
                value=value,
                reason="the local model proposed it; the cited page does not show it",
            )
        )
        return
    found.values[name] = FieldValue(
        value=value,
        normalized=normalized,
        provenance="local-model",
        evidence=[holder.evidence(value)],
    )


def _creator(found: ModelFields, item: object, pages: dict[int, FieldPage]) -> None:
    if not isinstance(item, dict):
        return
    name, page = _value_page({"value": item.get("name"), "page": item.get("page")})
    role = (
        item.get("role") if item.get("role") in ("author", "editor", "organization") else "author"
    )
    holder = pages.get(page) if page is not None else None
    if not name or holder is None or not holds(holder, name):
        if name:
            found.rejected.append(
                RejectedCandidate(
                    field="creators",
                    value=name,
                    reason="the local model proposed it; the cited page does not show it",
                )
            )
        return
    family, given = (name, "") if role == "organization" else split_name(name)
    found.creators.append(
        Creator(
            name=name,
            family=family,
            given=given,
            role=role,  # type: ignore[arg-type]
            provenance="local-model",
            evidence=[holder.evidence(name)],
        )
    )


def holds(page: FieldPage, value: str) -> bool:
    """Whether the page's text holds the value, compared as normalized words."""
    wanted = " ".join(words(value))
    return bool(wanted) and wanted in " ".join(words(page.text))


def normalized_value(name: str, value: str) -> str | None:
    """The comparable form of one scalar field's value, or None when it is not one."""
    if name == "isbn":
        return to_isbn13(value)
    if name == "year":
        digits = "".join(char for char in value if char.isdigit())
        return digits if len(digits) == 4 and plausible_year(int(digits)) else None
    if name == "edition":
        number = edition_number(value)
        return str(number) if number is not None else " ".join(value.split())
    return " ".join(words(value)) or None


def _value_page(item: object) -> tuple[str, int | None]:
    if not isinstance(item, dict):
        return "", None
    value, page = item.get("value"), item.get("page")
    text = " ".join(str(value).split()) if isinstance(value, (str, int)) else ""
    return text, page if isinstance(page, int) else None


def _page_text(pages: list[FieldPage]) -> str:
    parts = [f"=== PDF page {page.pdf_page} ===\n{page.text}" for page in pages]
    return "\n\n".join(parts)[:MAX_INPUT_CHARS]


def _object(text: str) -> dict[str, object]:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return {}
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}
