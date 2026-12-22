"""The publication history inside a package: reading it, and holding the corpus to it.

Every document key in a package reproduces from its recipe: the history derives the part from the
source, the segmentation descriptor, and the part's place, and the revision from the part and the
document's own bytes. A package holds exactly the documents its history says are current.
"""

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path

from book_ocr.contracts.keys import document_file_name
from book_ocr.contracts.package import MANIFEST_NAME, KnowledgePackageManifest
from book_ocr.contracts.projection import SOURCE_METADATA_SUFFIX
from book_ocr.contracts.publication import Publication, PublicationHistory
from book_ocr.contracts.segmentation import segmentation_name
from book_ocr.knowledge_package.constants import CORPUS_DIR
from book_ocr.knowledge_package.members import history_member
from book_ocr.recovery.publication.projection.history import (
    HistoryError,
    HistoryState,
    parse_history,
    read_history,
)


def package_history(files: dict[str, bytes], source_sha256: str) -> HistoryState:
    """The history a package's files carry for its source, with every descriptor."""
    member = history_member(source_sha256)
    if member not in files:
        raise HistoryError(f"missing member {member}")
    prefix = f"{CORPUS_DIR}/"
    corpus = {
        path.removeprefix(prefix): data for path, data in files.items() if path.startswith(prefix)
    }
    return parse_history(corpus, member.removeprefix(prefix))


def load_history(path: Path) -> HistoryState:
    """The history a caller names: a verified package, or a projection's history record."""
    from book_ocr.knowledge_package.verify import read_package

    if path.is_file() and path.suffix == ".json" and path.name != MANIFEST_NAME:
        return read_history(path)
    package = read_package(path)
    return package_history(package.files, package.manifest.source.sha256)


def history_problems(manifest: KnowledgePackageManifest, files: dict[str, bytes]) -> list[str]:
    """Where the corpus differs from the package's own publication history."""
    roles = {member.path: member.role for member in manifest.members}
    expected = history_member(manifest.source.sha256)
    named = [path for path, role in roles.items() if role == "publication-history"]
    if named != [expected]:
        return [f"the package needs exactly one publication history, {expected}"]
    try:
        state = package_history(files, manifest.source.sha256)
    except HistoryError as exc:
        return [str(exc)]
    record = state.record
    if record.source_sha256 != manifest.source.sha256:
        return [f"{expected} describes another source"]
    descriptors = {f"{CORPUS_DIR}/{segmentation_name(digest)}" for digest in state.segmentations}
    problems = [
        f"{path} is a segmentation the history does not name"
        for path, role in sorted(roles.items())
        if role == "segmentation" and path not in descriptors
    ]
    return problems + _document_problems(record, roles, files)


def _document_problems(
    record: PublicationHistory, roles: Mapping[str, str], files: dict[str, bytes]
) -> list[str]:
    current = {_document_member(row): row for row in record.current_publications()}
    documents = {path for path, role in roles.items() if role == "document"}
    problems = [
        f"{path} is not a current document of the history"
        for path in sorted(documents - {*current})
    ]
    for path, row in current.items():
        data = files.get(path)
        if path not in documents or data is None:
            problems.append(f"missing current document {path}")
        elif hashlib.sha256(data).hexdigest() != row.text_sha256:
            problems.append(f"{path} is not the text its key names")
        elif not _names_publication(files.get(path + SOURCE_METADATA_SUFFIX, b""), row):
            problems.append(f"{path}{SOURCE_METADATA_SUFFIX} names another publication")
    return problems


def _document_member(row: Publication) -> str:
    return f"{CORPUS_DIR}/{document_file_name(row.revision)}"


def _names_publication(data: bytes, row: Publication) -> bool:
    try:
        found = json.loads(data)
    except ValueError:
        return False
    return isinstance(found, dict) and (
        found.get("document_key"),
        found.get("document_part"),
        found.get("publication"),
        found.get("previous_publication"),
    ) == (row.revision, row.document, row.publication, row.previous)
