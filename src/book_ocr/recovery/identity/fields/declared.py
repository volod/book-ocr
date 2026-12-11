"""Values a person declared, accepted, or adopted: `identity/declared.json`.

The declarations override what the rules and the local model read, so they survive every
recomputation of the identity. Adopting another result's fields writes them here with
`adopted` provenance and a note naming the citation they came from; a value the operator
declared or accepted, and a field the operator cleared, stay as they are.
"""

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from book_ocr.contracts.identity import (
    FIELD_NAMES,
    Bibliographic,
    Creator,
    DocumentIdentity,
    FieldName,
    FieldValue,
    IdentityDeclarations,
)
from book_ocr.recovery.identity.constants import IDENTITY_DIRNAME

DECLARED_FILENAME = "declared.json"
# Provenances of a value someone decided; an adoption does not replace them.
_DECIDED = frozenset({"operator", "agent", "agent-image"})


def declared_path(run_dir: Path) -> Path:
    return run_dir / IDENTITY_DIRNAME / DECLARED_FILENAME


def read_declarations(run_dir: Path) -> IdentityDeclarations | None:
    path = declared_path(run_dir)
    if not path.is_file():
        return None
    return IdentityDeclarations.model_validate_json(path.read_text(encoding="utf-8"))


def write_declarations(run_dir: Path, declarations: IdentityDeclarations) -> Path:
    path = declared_path(run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = declarations.model_dump(mode="json")
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8"
    )
    return path


def no_declarations() -> IdentityDeclarations:
    return IdentityDeclarations()


def declares(declared: IdentityDeclarations, name: FieldName) -> bool:
    """Whether a person already decided the field: declared a value or cleared it."""
    return name in declared.cleared or getattr(declared, name) is not None


def declare(
    declared: IdentityDeclarations,
    name: FieldName,
    value: FieldValue | None = None,
    creators: Sequence[Creator] = (),
) -> IdentityDeclarations:
    """The declarations with one field set: a value, or for `creators` the list."""
    payload = declared.model_dump()
    if name == "creators":
        payload[name] = [creator.model_dump() for creator in creators]
    else:
        payload[name] = value.model_dump() if value is not None else None
    payload["cleared"] = [field for field in declared.cleared if field != name]
    return IdentityDeclarations.model_validate(payload)


def clear(declared: IdentityDeclarations, name: FieldName) -> IdentityDeclarations:
    """The declarations with one field cleared, so no source fills it again."""
    payload = declared.model_dump()
    payload[name] = None
    payload["cleared"] = [f for f in FIELD_NAMES if f in {*declared.cleared, name}]
    return IdentityDeclarations.model_validate(payload)


def declarations_digest(run_dir: Path) -> str | None:
    path = declared_path(run_dir)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def adoption(other: DocumentIdentity) -> IdentityDeclarations:
    """Declarations that copy another result's bibliographic fields, naming its citation."""
    note = f"adopted from: {other.citation}"
    bib = other.bibliographic

    def adopt(value: FieldValue | None) -> FieldValue | None:
        if value is None:
            return None
        return FieldValue(
            value=value.value, normalized=value.normalized, provenance="adopted", note=note
        )

    primary = next((isbn for isbn in bib.isbns if isbn.normalized == bib.primary_isbn), None)
    return IdentityDeclarations(
        title=adopt(bib.title),
        subtitle=adopt(bib.subtitle),
        creators=[
            Creator(name=c.name, family=c.family, given=c.given, role=c.role, provenance="adopted")
            for c in bib.creators
        ]
        or None,
        edition=adopt(bib.edition),
        year=adopt(bib.year),
        publisher=adopt(bib.publisher),
        isbn=adopt(primary),
    )


def with_adoption(
    existing: IdentityDeclarations | None, adopted: IdentityDeclarations
) -> IdentityDeclarations:
    """The adopted fields, except where a person or an agent already decided a field: a later
    adoption replaces an earlier one, never a declaration or a cleared field."""
    if existing is None:
        return adopted
    merged = adopted
    for name in FIELD_NAMES:
        if name in existing.cleared:
            merged = clear(merged, name)
        elif name == "creators":
            if existing.creators and existing.creators[0].provenance in _DECIDED:
                merged = declare(merged, name, creators=existing.creators)
        else:
            value: FieldValue | None = getattr(existing, name)
            if value is not None and value.provenance in _DECIDED:
                merged = declare(merged, name, value)
    return merged


def apply_declarations(bib: Bibliographic, declared: IdentityDeclarations | None) -> Bibliographic:
    """The fields with every declared value in place and every cleared field removed."""
    if declared is None:
        return bib
    update: dict[str, object] = {}
    for name in ("title", "subtitle", "edition", "year", "publisher"):
        value = getattr(declared, name)
        if value is not None:
            update[name] = value
    if declared.creators is not None:
        update["creators"] = declared.creators
    if declared.isbn is not None:
        isbns = [isbn for isbn in bib.isbns if isbn.normalized != declared.isbn.normalized]
        update["isbns"] = sorted([*isbns, declared.isbn], key=lambda isbn: isbn.normalized)
        update["primary_isbn"] = declared.isbn.normalized
    for name in declared.cleared:
        if name == "creators":
            update["creators"] = []
        elif name == "isbn":
            update["isbns"], update["primary_isbn"] = [], None
        else:
            update[name] = None
    return bib.model_copy(update=update)
