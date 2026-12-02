"""Read a knowledge package and refuse it unless every member is the one its manifest names.

Verification is what a consumer's import relies on: each listed member exists with its recorded
SHA-256 and size, nothing unlisted is present, the fixed members and every document's sidecars
are listed, each member with a contract validates as it, and
the declared redistribution class is on the manifest and on every member that can carry it.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from book_ocr.contracts.catalog import ContractError, read_current
from book_ocr.contracts.package import MANIFEST_NAME, KnowledgePackageManifest, PackageMember
from book_ocr.package.archive import read_files
from book_ocr.package.members import member_set_problems

_ACCESS_RIGHTS = "dcterms:accessRights"
_LICENCE_FIELD = "licence"


class PackageError(ValueError):
    """A knowledge package that does not match its own manifest."""


@dataclass(frozen=True, slots=True)
class KnowledgePackage:
    """A verified package: its manifest and every member's bytes."""

    manifest: KnowledgePackageManifest
    files: dict[str, bytes]
    package_sha256: str

    def member(self, path: str) -> bytes:
        """The bytes of the listed member at ``path``."""
        if path == MANIFEST_NAME or path not in self.files:
            raise KeyError(path)
        return self.files[path]


def read_package(path: Path) -> KnowledgePackage:
    """Verify the package at ``path`` (a directory or a ZIP) and return it."""
    try:
        files = read_files(path)
    except ValueError as exc:
        raise PackageError(str(exc)) from exc
    raw = files.get(MANIFEST_NAME)
    if raw is None:
        raise PackageError(f"{path} has no {MANIFEST_NAME}")
    try:
        manifest = KnowledgePackageManifest.model_validate_json(raw)
    except ValueError as exc:
        raise PackageError(f"{path}: invalid manifest: {exc}") from exc
    problems = _problems(manifest, files)
    if problems:
        raise PackageError(f"{path}: " + "; ".join(problems))
    return KnowledgePackage(manifest, files, hashlib.sha256(raw).hexdigest())


def verify_package(path: Path) -> KnowledgePackageManifest:
    """The manifest of the package at ``path``, once every member has verified."""
    return read_package(path).manifest


def _problems(manifest: KnowledgePackageManifest, files: dict[str, bytes]) -> list[str]:
    listed = {member.path: member for member in manifest.members}
    unlisted = sorted(set(files) - set(listed) - {MANIFEST_NAME})
    problems = [f"unlisted file {name}" for name in unlisted]
    problems.extend(member_set_problems(manifest.members))
    for member in manifest.members:
        data = files.get(member.path)
        if data is None:
            problems.append(f"missing member {member.path}")
        elif (hashlib.sha256(data).hexdigest(), len(data)) != (member.sha256, member.size_bytes):
            problems.append(f"{member.path} does not match its manifest digest")
        else:
            problems.extend(_content_problems(member, data, manifest.licence))
    return problems


def _content_problems(member: PackageMember, data: bytes, licence: str) -> list[str]:
    if member.role == "skos":
        expected = f'{_ACCESS_RIGHTS} "{licence}"'
        return [] if expected in data.decode("utf-8") else [f"{member.path} lacks {expected}"]
    if member.schema_id is None and member.role != "metadata":
        return []
    try:
        payload = json.loads(data)
        if member.schema_id is not None:
            record = read_current(payload, source=member.path)
            if record.model_dump().get("schema_id") != member.schema_id:
                return [f"{member.path} is not a {member.schema_id} record"]
    except (ContractError, ValueError) as exc:
        return [f"{member.path}: {exc}"]
    if member.role in ("citations", "references"):
        return []
    found = payload.get(_LICENCE_FIELD) if isinstance(payload, dict) else None
    return [] if found == licence else [f"{member.path} records class {found!r}, not {licence!r}"]
