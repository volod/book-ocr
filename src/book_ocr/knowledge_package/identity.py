"""The book a package holds: its manifest's identity block and the members that agree with it.

A 2.1.0 package names the result's citation once in its manifest. The identity record, the
anchors record, the scan condition, and every document's metadata name the same result, and every
document opens with the extended name its metadata records. A 2.0.0 package predates all of this.
"""

import json

from book_ocr.contracts.identity import ContentAnchors, DocumentIdentity
from book_ocr.contracts.package import (
    PACKAGE_SCHEMA_VERSION,
    KnowledgePackageManifest,
    PackageIdentity,
)
from book_ocr.contracts.projection import SOURCE_METADATA_SUFFIX
from book_ocr.contracts.scan_condition import (
    SCAN_CONDITION_PREVIOUS_VERSION,
    SCAN_CONDITION_SCHEMA_VERSION,
    ScanCondition,
)
from book_ocr.knowledge_package.constants import ANCHORS_MEMBER, IDENTITY_MEMBER
from book_ocr.recovery.identity.constants import KEY_TOKENS, MIN_ANCHORS
from book_ocr.recovery.identity.textkey import token_hex
from book_ocr.recovery.publication.projection.front import front_matter

_CITATION_FIELD = "document_citation"
_NAME_FIELD = "extended_name"


def package_identity(identity: DocumentIdentity) -> PackageIdentity:
    """The manifest's identity block for a run's identity record."""
    return PackageIdentity(
        citation=identity.citation,
        level=identity.level,
        folder_name=identity.folder_name,
        primary_isbn=identity.bibliographic.primary_isbn,
        text_key=[token.token for token in identity.text_key.tokens],
    )


def condition_version(manifest: KnowledgePackageManifest) -> str:
    """The scan-condition version a manifest of this version holds."""
    if manifest.schema_version == PACKAGE_SCHEMA_VERSION:
        return SCAN_CONDITION_SCHEMA_VERSION
    return SCAN_CONDITION_PREVIOUS_VERSION


def identity_problems(manifest: KnowledgePackageManifest, files: dict[str, bytes]) -> list[str]:
    """Where a member names another book than the manifest, or a document its own name."""
    block = manifest.identity
    if block is None:
        return []
    problems = _record_problems(manifest, block, files)
    for path in sorted(files):
        if path.endswith(SOURCE_METADATA_SUFFIX):
            problems.extend(_document_problems(path, block.citation, files))
    return problems


def condition_citation_problems(
    path: str, record: ScanCondition, manifest: KnowledgePackageManifest
) -> list[str]:
    """The scan condition's version and citation, against the manifest's."""
    problems: list[str] = []
    if record.schema_version != condition_version(manifest):
        problems.append(f"{path} is {record.schema_version}, not {condition_version(manifest)}")
    cited = manifest.identity.citation if manifest.identity is not None else None
    if record.document_citation != cited:
        problems.append(f"{path} names another citation than the manifest")
    return problems


def _record_problems(
    manifest: KnowledgePackageManifest, block: PackageIdentity, files: dict[str, bytes]
) -> list[str]:
    try:
        identity = DocumentIdentity.model_validate_json(files.get(IDENTITY_MEMBER, b""))
        anchors = ContentAnchors.model_validate_json(files.get(ANCHORS_MEMBER, b""))
    except ValueError:
        return []  # A missing or invalid record is already named by the member checks.
    problems: list[str] = []
    if package_identity(identity) != block:
        problems.append(f"{IDENTITY_MEMBER} does not match the manifest's identity block")
    if manifest.source.sha256 not in (identity.source_sha256, anchors.source_sha256):
        problems.append("the identity records describe another source")
    elif identity.source_sha256 != anchors.source_sha256:
        problems.append(f"{ANCHORS_MEMBER} describes another source than {IDENTITY_MEMBER}")
    if not _anchors_match(identity, anchors):
        problems.append(f"{ANCHORS_MEMBER} does not match the identity text key")
    return problems


def _anchors_match(identity: DocumentIdentity, anchors: ContentAnchors) -> bool:
    key = identity.text_key
    if (len(anchors.anchors), anchors.shingle_words, anchors.sample_rate) != (
        key.anchors,
        key.shingle_words,
        key.sample_rate,
    ):
        return False
    smallest = anchors.anchors[:KEY_TOKENS] if key.anchors >= MIN_ANCHORS else []
    return [token.token for token in key.tokens] == [
        token_hex(int(value, 16)) for value in smallest
    ]


def _document_problems(path: str, citation: str, files: dict[str, bytes]) -> list[str]:
    try:
        row = json.loads(files[path])
    except ValueError:
        return []  # The member checks name an unreadable sidecar.
    if not isinstance(row, dict):
        return []
    if row.get(_CITATION_FIELD) != citation:
        return [f"{path} names another citation than the manifest"]
    name = row.get(_NAME_FIELD)
    document = files.get(path.removesuffix(SOURCE_METADATA_SUFFIX), b"").decode("utf-8", "replace")
    if not isinstance(name, str) or not document.startswith(front_matter(name)):
        return [f"{path}: its document does not open with its extended name"]
    return []
