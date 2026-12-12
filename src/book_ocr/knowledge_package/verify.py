"""Read a knowledge package and refuse it unless every member is the one its manifest names.

Verification is what a consumer's import relies on: each listed member exists with its recorded
SHA-256 and size, nothing unlisted is present, the fixed members and every document's sidecars
are listed, each member with a contract validates as it, the scan condition describes the
package's source and names none of its pages past the page count, the declared
redistribution class is on the manifest and on every member that can carry it, and (2.1.0) every
member names the book the manifest's identity block names. A 2.0.0 package verifies against the
contracts it was written with.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from rdflib import DCTERMS, RDF, SKOS, Graph, Literal
from rdflib.exceptions import ParserError

from book_ocr.contracts.catalog import ContractError, read_current
from book_ocr.contracts.package import MANIFEST_NAME, KnowledgePackageManifest, PackageMember
from book_ocr.contracts.scan_condition import ScanCondition
from book_ocr.knowledge_package.archive import read_files
from book_ocr.knowledge_package.identity import condition_citation_problems, identity_problems
from book_ocr.knowledge_package.members import (
    contract_digests,
    member_role,
    member_set_problems,
    scan_condition_member,
)

_LICENCE_FIELD = "licence"
# Members whose contract has no place for the declared class.
_UNCLASSED_ROLES = frozenset(("citations", "references", "identity", "anchors"))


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
    expected = contract_digests(manifest.schema_version)
    if sorted(manifest.contracts, key=lambda row: row.schema_id) != expected:
        problems.append(
            "manifest contract identities, versions, or digests differ from the catalog"
        )
    problems.extend(member_set_problems(manifest.members, manifest.schema_version))
    for member in manifest.members:
        data = files.get(member.path)
        if data is None:
            problems.append(f"missing member {member.path}")
        elif (hashlib.sha256(data).hexdigest(), len(data)) != (member.sha256, member.size_bytes):
            problems.append(f"{member.path} does not match its manifest digest")
        else:
            problems.extend(_content_problems(member, data, manifest))
    problems.extend(_condition_problems(manifest, files))
    problems.extend(identity_problems(manifest, files))
    return problems


def _condition_problems(manifest: KnowledgePackageManifest, files: dict[str, bytes]) -> list[str]:
    """One scan condition, named for this package's source, naming only its pages."""
    expected = scan_condition_member(manifest.source.sha256)
    paths = [member.path for member in manifest.members if member.role == "scan-condition"]
    problems = [
        f"{path} is not named for the package's source" for path in paths if path != expected
    ]
    if len(paths) != 1:
        problems.append(f"{len(paths)} scan-condition members, not one")
    data = files.get(expected)
    if data is None:
        return problems
    try:
        record = ScanCondition.model_validate_json(data)
    except ValueError:
        return problems  # The member's contract check already names it.
    if record.source_sha256 != manifest.source.sha256:
        problems.append(f"{expected} describes another source")
    if record.page_count != manifest.source.page_count:
        problems.append(
            f"{expected} counts {record.page_count} pages, "
            f"not the source's {manifest.source.page_count}"
        )
    problems.extend(condition_citation_problems(expected, record, manifest))
    return problems


def _content_problems(
    member: PackageMember, data: bytes, manifest: KnowledgePackageManifest
) -> list[str]:
    try:
        role, schema_id = member_role(member.path)
    except ValueError as exc:
        return [str(exc)]
    if (member.role, member.schema_id) != (role, schema_id):
        return [f"{member.path} has the wrong manifest role or contract"]
    licence = manifest.licence
    if member.role == "skos":
        citation = manifest.identity.citation if manifest.identity is not None else None
        return _skos_problems(member.path, data, licence, citation)
    if member.schema_id is None and member.role != "metadata":
        return []
    try:
        payload = json.loads(data)
        if not isinstance(payload, dict):
            return [f"{member.path}: expected a JSON object"]
        if member.schema_id is not None:
            record = read_current(payload, source=member.path)
            if record.model_dump().get("schema_id") != member.schema_id:
                return [f"{member.path} is not a {member.schema_id} record"]
    except (ContractError, ValueError) as exc:
        return [f"{member.path}: {exc}"]
    if member.role in _UNCLASSED_ROLES:
        return []
    found = payload.get(_LICENCE_FIELD)
    return [] if found == licence else [f"{member.path} records class {found!r}, not {licence!r}"]


def _skos_problems(path: str, data: bytes, licence: str, citation: str | None) -> list[str]:
    try:
        graph = Graph().parse(
            data=data, format="turtle", publicID="https://book-ocr.invalid/package/"
        )
    except (ParserError, SyntaxError, UnicodeError):
        return [f"{path}: invalid SKOS Turtle"]
    schemes = set(graph.subjects(RDF.type, SKOS.ConceptScheme))
    if len(schemes) != 1:
        return [f"{path}: expected one SKOS concept scheme"]
    (scheme,) = schemes
    problems: list[str] = []
    if set(graph.objects(scheme, DCTERMS.accessRights)) != {Literal(licence)}:
        problems.append(f"{path}: concept scheme must declare access rights {licence!r}")
    if citation is not None and set(graph.objects(scheme, DCTERMS.bibliographicCitation)) != {
        Literal(citation)
    }:
        problems.append(f"{path}: concept scheme citation differs from the manifest")
    return problems
