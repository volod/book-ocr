"""What each package member is, and the contracts the manifest names."""

import hashlib
import re
from pathlib import Path

from kn_ontology.contracts.graph import GRAPH_SCHEMA_ID
from kn_ontology.contracts.ontology import ONTOLOGY_SCHEMA_ID
from kn_ontology.contracts.taxonomy import TAXONOMY_SCHEMA_ID

from book_ocr.contracts.catalog import family, schema_digest
from book_ocr.contracts.identity import ANCHORS_SCHEMA_ID, IDENTITY_SCHEMA_ID
from book_ocr.contracts.keys import DOCUMENT_SUFFIX
from book_ocr.contracts.package import (
    PACKAGE_SCHEMA_ID,
    SUMMARY_SCHEMA_ID,
    ContractDigest,
    MemberRole,
    PackageMember,
)
from book_ocr.contracts.projection import (
    CITATION_SUFFIX,
    CITATIONS_SCHEMA_ID,
    REFERENCE_SIDECAR_SUFFIX,
    SOURCE_METADATA_SUFFIX,
)
from book_ocr.contracts.publication import HISTORY_NAME_PATTERN, HISTORY_SCHEMA_ID, history_name
from book_ocr.contracts.references import REFERENCES_SCHEMA_ID
from book_ocr.contracts.scan_condition import (
    SCAN_CONDITION_NAME_PATTERN,
    SCAN_CONDITION_SCHEMA_ID,
    scan_condition_name,
)
from book_ocr.contracts.segmentation import SEGMENTATION_NAME_PATTERN, SEGMENTATION_SCHEMA_ID
from book_ocr.knowledge_package.constants import (
    ANCHORS_MEMBER,
    CORPUS_DIR,
    GRAPH_MEMBER,
    IDENTITY_MEMBER,
    MAPPINGS_MEMBER,
    ONTOLOGY_MEMBER,
    SKOS_MEMBER,
    SUMMARY_MEMBER,
)

_FIXED: dict[str, tuple[MemberRole, str | None]] = {
    ONTOLOGY_MEMBER: ("ontology", ONTOLOGY_SCHEMA_ID),
    SKOS_MEMBER: ("skos", None),
    MAPPINGS_MEMBER: ("mappings", TAXONOMY_SCHEMA_ID),
    GRAPH_MEMBER: ("graph", GRAPH_SCHEMA_ID),
    SUMMARY_MEMBER: ("review-summary", SUMMARY_SCHEMA_ID),
    IDENTITY_MEMBER: ("identity", IDENTITY_SCHEMA_ID),
    ANCHORS_MEMBER: ("anchors", ANCHORS_SCHEMA_ID),
}
# Corpus members named for a digest rather than a document.
_NAMED: tuple[tuple[re.Pattern[str], MemberRole, str], ...] = (
    (re.compile(SCAN_CONDITION_NAME_PATTERN), "scan-condition", SCAN_CONDITION_SCHEMA_ID),
    (re.compile(HISTORY_NAME_PATTERN), "publication-history", HISTORY_SCHEMA_ID),
    (re.compile(SEGMENTATION_NAME_PATTERN), "segmentation", SEGMENTATION_SCHEMA_ID),
)
_CORPUS: tuple[tuple[str, MemberRole, str | None], ...] = (
    (CITATION_SUFFIX, "citations", CITATIONS_SCHEMA_ID),
    (REFERENCE_SIDECAR_SUFFIX, "references", REFERENCES_SCHEMA_ID),
    (SOURCE_METADATA_SUFFIX, "metadata", None),
    (DOCUMENT_SUFFIX, "document", None),
)
_SIDECAR_ROLES: frozenset[MemberRole] = frozenset(("citations", "references", "metadata"))


def scan_condition_member(source_sha256: str) -> str:
    """The package path of the scan-condition record of the source with this SHA-256."""
    return f"{CORPUS_DIR}/{scan_condition_name(source_sha256)}"


def history_member(source_sha256: str) -> str:
    """The package path of the publication history of the source with this SHA-256."""
    return f"{CORPUS_DIR}/{history_name(source_sha256)}"


def member_role(path: str) -> tuple[MemberRole, str | None]:
    """The role and contract of the member at ``path``; anything else is refused."""
    if path in _FIXED:
        return _FIXED[path]
    folder, _, name = path.partition("/")
    if folder == CORPUS_DIR and "/" not in name:
        for pattern, named_role, named_schema in _NAMED:
            if pattern.fullmatch(name):
                return named_role, named_schema
        for suffix, role, schema_id in _CORPUS:
            if name.endswith(suffix) and len(name) > len(suffix):
                return role, schema_id
    raise ValueError(f"{path} is not a knowledge package member")


def member_set_problems(members: list[PackageMember]) -> list[str]:
    """What the listed members lack: a fixed member, or a document's sidecar, or its document.

    Every document carries its citations, references, and metadata sidecars; the metadata is the
    only member that binds a document to the declared class, so a package without it is refused.
    """
    paths = {member.path for member in members}
    problems = [f"missing member {path}" for path in _FIXED if path not in paths]
    expected: set[str] = set()
    for member in members:
        if member.role == "document":
            stem = member.path.removesuffix(DOCUMENT_SUFFIX)
            sidecars = (
                stem + CITATION_SUFFIX,
                member.path + REFERENCE_SIDECAR_SUFFIX,
                member.path + SOURCE_METADATA_SUFFIX,
            )
            expected.update(sidecars)
            problems += [
                f"{member.path} lacks its sidecar {path}" for path in sidecars if path not in paths
            ]
    strays = sorted(
        member.path
        for member in members
        if member.role in _SIDECAR_ROLES and member.path not in expected
    )
    return problems + [f"{path} has no document" for path in strays]


def describe(path: str, data: bytes) -> PackageMember:
    """One manifest row for ``data`` stored at ``path``."""
    role, schema_id = member_role(path)
    return PackageMember(
        path=path,
        role=role,
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
        schema_id=schema_id,
    )


def contract_digests() -> list[ContractDigest]:
    """The current contracts of every member role, plus the manifest itself."""
    schemas = {PACKAGE_SCHEMA_ID, *(schema_id for _, _, schema_id in _NAMED)}
    schemas.update(schema_id for _, schema_id in _FIXED.values() if schema_id is not None)
    schemas.update(schema_id for _, _, schema_id in _CORPUS if schema_id is not None)
    return [
        ContractDigest(
            schema_id=schema_id,
            schema_version=family(schema_id).version,
            sha256=schema_digest(schema_id),
        )
        for schema_id in sorted(schemas)
    ]


def staged_files(root: Path) -> dict[str, bytes]:
    """Every file under ``root`` by its relative POSIX path. A link or other entry is refused."""
    found: dict[str, bytes] = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f"{path} is not a regular file")
        if path.is_file():
            found[path.relative_to(root).as_posix()] = path.read_bytes()
    return found
