"""Every document reference in a package is a `book` key of one of its own documents.

The ontology core leaves `doc_id` to its producer as a plain string, so its schemas cannot refuse
another kind of key. This check does, in every JSON member: the field accepts only `book` keys,
the key names a document of the package, and a span beside it lies inside that document, counted in
Unicode scalar values of the decoded file.
"""

import json
from collections.abc import Iterator

from kn_ontology.keys import KeyErrorDetail

from book_ocr.contracts.keys import DOCUMENT_SUFFIX, document_file_name, require_document_key
from book_ocr.contracts.package import KnowledgePackageManifest
from book_ocr.contracts.projection import CITATION_SUFFIX, REFERENCE_SIDECAR_SUFFIX
from book_ocr.knowledge_package.constants import CORPUS_DIR

_REFERENCE_FIELD = "doc_id"


def reference_problems(manifest: KnowledgePackageManifest, files: dict[str, bytes]) -> list[str]:
    """References of a wrong kind, to an absent document, or past the end of their document."""
    lengths = {
        member.path: len(files[member.path].decode("utf-8", "replace"))
        for member in manifest.members
        if member.role == "document" and member.path in files
    }
    problems: list[str] = []
    for member in manifest.members:
        if not member.path.endswith(".json") or member.path not in files:
            continue
        try:
            payload = json.loads(files[member.path])
        except ValueError:
            continue  # The member checks name an unreadable record.
        found = {_problem(row, lengths) for row in _rows(payload)}
        found.add(_own_problem(member.path, payload))
        problems += [f"{member.path}: {problem}" for problem in sorted(found - {""})]
    return problems


def _rows(value: object) -> Iterator[dict[str, object]]:
    """Every object below ``value`` that names a document."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            if _REFERENCE_FIELD in item:
                yield item
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)


def _problem(row: dict[str, object], lengths: dict[str, int]) -> str:
    value = row[_REFERENCE_FIELD]
    try:
        path = f"{CORPUS_DIR}/{document_file_name(require_document_key(value))}"
    except KeyErrorDetail as exc:
        return f"document reference {value!r} is refused ({exc.category})"
    if path not in lengths:
        return f"document reference {value} names no document of this package"
    end = row.get("char_end")
    if isinstance(end, int) and end > lengths[path]:
        return f"a span ends past the end of document {value}"
    return ""


def _own_problem(path: str, payload: object) -> str:
    """A document's citation and reference sidecars name that document."""
    for suffix in (CITATION_SUFFIX, DOCUMENT_SUFFIX + REFERENCE_SIDECAR_SUFFIX):
        if path.endswith(suffix) and isinstance(payload, dict):
            own = path.removeprefix(f"{CORPUS_DIR}/").removesuffix(suffix)
            if payload.get(_REFERENCE_FIELD) != own:
                return "the sidecar names another document"
    return ""
