"""The bibliographic fields of one result: rules first, then the local model, then people.

Rules read the ISBNs, the copyright year, the edition statement, structured records, the
title page, and the running headers. A local model, when one is given, fills only the fields
the rules left empty, and only with values its cited page holds. Declared and adopted values
override both.
"""

from dataclasses import dataclass, field
from pathlib import Path

from book_ocr.contracts.identity import Bibliographic, RejectedCandidate
from book_ocr.recovery.identity.fields.declared import (
    apply_declarations,
    declarations_digest,
    read_declarations,
)
from book_ocr.recovery.identity.fields.model import FieldModel, model_fields
from book_ocr.recovery.identity.fields.pages import field_pages
from book_ocr.recovery.identity.fields.rules import rule_fields
from book_ocr.recovery.publication.vault.types import BookLoad

DECLARED_INPUT = "declared_sha256"
MODEL_INPUT = "model_cache_key"


@dataclass(frozen=True, slots=True)
class FieldOptions:
    """The local model that may propose fields; None leaves the rules alone."""

    model: FieldModel | None = None


@dataclass(frozen=True, slots=True)
class ReadFields:
    bibliographic: Bibliographic
    rejected: list[RejectedCandidate]
    inputs: dict[str, str] = field(default_factory=dict)


def read_fields(
    run_dir: Path, loaded: BookLoad, language: str, options: FieldOptions
) -> ReadFields:
    """Every bibliographic field the result supports, and the candidates refused."""
    pages = field_pages(loaded)
    ruled = rule_fields(pages, loaded.structure)
    bib = ruled.bibliographic.model_copy(update={"language": language})
    rejected = list(ruled.rejected)
    inputs: dict[str, str] = {}
    if options.model is not None and pages:
        proposed = model_fields(run_dir, pages, options.model)
        update: dict[str, object] = {
            name: value
            for name, value in proposed.values.items()
            if name != "isbn" and getattr(bib, name) is None
        }
        if not bib.creators and proposed.creators:
            update["creators"] = proposed.creators
        isbn = proposed.values.get("isbn")
        if bib.primary_isbn is None and isbn is not None:
            update["isbns"], update["primary_isbn"] = [isbn], isbn.normalized
        bib = bib.model_copy(update=update)
        rejected += proposed.rejected
        inputs[MODEL_INPUT] = proposed.cache_key
    bib = apply_declarations(bib, read_declarations(run_dir))
    digest = declarations_digest(run_dir)
    if digest is not None:
        inputs[DECLARED_INPUT] = digest
    return ReadFields(Bibliographic.model_validate(bib.model_dump()), rejected, inputs)
