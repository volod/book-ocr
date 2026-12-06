"""What each package member is, and the contracts the manifest names."""

import hashlib
import re
from pathlib import Path

from book_ocr.contracts.catalog import family, schema_digest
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
from book_ocr.contracts.references import REFERENCES_SCHEMA_ID
from book_ocr.contracts.scan_condition import (
    SCAN_CONDITION_NAME_PATTERN,
    SCAN_CONDITION_SCHEMA_ID,
    scan_condition_name,
)
from book_ocr.knowledge.core.contracts.graph import GRAPH_SCHEMA_ID
from book_ocr.knowledge.core.contracts.ontology import ONTOLOGY_SCHEMA_ID
from book_ocr.knowledge.core.contracts.taxonomy import TAXONOMY_SCHEMA_ID
from book_ocr.knowledge_package.constants import (
    CORPUS_DIR,
    DOCUMENT_SUFFIX,
    GRAPH_MEMBER,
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
}
_CORPUS: tuple[tuple[str, MemberRole, str | None], ...] = (
    (CITATION_SUFFIX, "citations", CITATIONS_SCHEMA_ID),
    (REFERENCE_SIDECAR_SUFFIX, "references", REFERENCES_SCHEMA_ID),
    (SOURCE_METADATA_SUFFIX, "metadata", None),
    (DOCUMENT_SUFFIX, "document", None),
)
_SIDECAR_ROLES: frozenset[MemberRole] = frozenset(("citations", "references", "metadata"))
_SCAN_CONDITION = re.compile(SCAN_CONDITION_NAME_PATTERN)
# Every contract a member validates as, and the manifest's own.
PACKAGE_CONTRACTS = (
    CITATIONS_SCHEMA_ID,
    REFERENCES_SCHEMA_ID,
    ONTOLOGY_SCHEMA_ID,
    TAXONOMY_SCHEMA_ID,
    GRAPH_SCHEMA_ID,
    SUMMARY_SCHEMA_ID,
    SCAN_CONDITION_SCHEMA_ID,
    PACKAGE_SCHEMA_ID,
)


def scan_condition_member(source_sha256: str) -> str:
    """The package path of the scan-condition record of the source with this SHA-256."""
    return f"{CORPUS_DIR}/{scan_condition_name(source_sha256)}"


def member_role(path: str) -> tuple[MemberRole, str | None]:
    """The role and contract of the member at ``path``; anything else is refused."""
    if path in _FIXED:
        return _FIXED[path]
    folder, _, name = path.partition("/")
    if folder == CORPUS_DIR and "/" not in name:
        if _SCAN_CONDITION.match(name):
            return "scan-condition", SCAN_CONDITION_SCHEMA_ID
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
    return [
        ContractDigest(
            schema_id=schema_id,
            schema_version=family(schema_id).version,
            sha256=schema_digest(schema_id),
        )
        for schema_id in sorted(PACKAGE_CONTRACTS)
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
