"""Write the knowledge package of one recovery run.

Every member comes from one projection of the run, built with the same section cap, slug, and
grammar, so each evidence span in the ontology, the mappings, and the graph opens in the package's
own corpus. The operator's declared class is stamped on every member. The package is assembled
beside its target and moved into place: an interrupted publication leaves the target untouched,
and the next one discards the leftover and writes the same bytes.
"""

import hashlib
import json
import logging
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from kn_ontology import project_info as ontology_info
from kn_ontology.contracts.taxonomy import BookTaxonomyMappings
from kn_ontology.graph.skos import skos_turtle

from book_ocr.contracts.identity import DocumentIdentity
from book_ocr.contracts.package import (
    MANIFEST_NAME,
    KnowledgePackageManifest,
    PackageSettings,
    PackageSource,
)
from book_ocr.contracts.projection import SOURCE_METADATA_SUFFIX, RedistributionClass
from book_ocr.knowledge.graph.build import graph_json, knowledge_records
from book_ocr.knowledge.ontology.build import ontology_json
from book_ocr.knowledge.taxonomy.build import taxonomy_json
from book_ocr.knowledge_package.constants import (
    ANCHORS_MEMBER,
    CORPUS_DIR,
    GRAPH_MEMBER,
    IDENTITY_MEMBER,
    MAPPINGS_MEMBER,
    ONTOLOGY_MEMBER,
    PARTIAL_SUFFIX,
    REPLACED_SUFFIX,
    SKOS_MEMBER,
    STAGING_SUFFIX,
    SUMMARY_MEMBER,
    ZIP_SUFFIX,
)
from book_ocr.knowledge_package.identity import package_identity
from book_ocr.knowledge_package.members import contract_digests, describe, staged_files
from book_ocr.knowledge_package.publish import publish_directory, publish_zip, refuse_target
from book_ocr.knowledge_package.summary import review_summary
from book_ocr.recovery.identity.record import anchors_path, identity_path, read_identity
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.publication.projection.build import project_corpus, require_licence
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP
from book_ocr.support.fsutil import sha256_file
from book_ocr.support.metadata import project_info

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PackageResult:
    """Where the package is, its manifest, and its identity."""

    path: Path
    manifest: KnowledgePackageManifest
    package_sha256: str
    archive_sha256: str | None
    unchanged: bool


def write_package(
    run_dir: Path,
    out: Path,
    licence: str,
    *,
    language: str | None = None,
    section_cap: int = SECTION_CHAR_CAP,
    slug: str | None = None,
    reference_grammar: Path | None = None,
    candidate_config: Path | None = None,
) -> PackageResult:
    """Package ``run_dir`` at ``out``: a ZIP when it ends in `.zip`, else a directory."""
    chosen = require_licence(licence)
    refuse_target(out, run_dir)
    staging = out.with_name(out.name + STAGING_SUFFIX)
    for suffix in (STAGING_SUFFIX, PARTIAL_SUFFIX, REPLACED_SUFFIX):
        leftover = out.with_name(out.name + suffix)
        _discard(leftover)
    corpus = staging / CORPUS_DIR
    project_corpus(
        run_dir,
        corpus,
        chosen,
        language=language,
        section_cap=section_cap,
        slug=slug,
        reference_grammar=reference_grammar,
    )
    spoken = language or _recorded_language(corpus)
    records = knowledge_records(
        run_dir,
        language=spoken,
        section_cap=section_cap,
        slug=slug,
        reference_grammar=reference_grammar,
        candidate_config=candidate_config,
    )
    source_sha = records.ontology.source_sha256
    alignment = records.alignment or BookTaxonomyMappings(
        source_sha256=source_sha, schemes=[], mappings=[]
    )
    stamp = {"licence": chosen}
    graph = records.graph.model_copy(update=stamp)
    summary = review_summary(run_dir, corpus, chosen, source_sha)
    _write(staging, ONTOLOGY_MEMBER, ontology_json(records.ontology.model_copy(update=stamp)))
    _write(staging, MAPPINGS_MEMBER, taxonomy_json(alignment.model_copy(update=stamp)))
    _write(staging, GRAPH_MEMBER, graph_json(graph))
    identity = _copy_identity(run_dir, staging)
    _write(staging, SKOS_MEMBER, skos_turtle(graph, citation=identity.citation))
    _write(staging, SUMMARY_MEMBER, _json(summary.model_dump(mode="json")))
    files = staged_files(staging)
    manifest = _manifest(
        run_dir,
        identity,
        files,
        chosen,
        spoken,
        section_cap,
        slug,
        reference_grammar,
        candidate_config,
    )
    manifest_bytes = _json(manifest.model_dump(mode="json")).encode("utf-8")
    (staging / MANIFEST_NAME).write_bytes(manifest_bytes)
    files[MANIFEST_NAME] = manifest_bytes
    if out.name.endswith(ZIP_SUFFIX):
        unchanged = publish_zip(files, out)
        archive_sha: str | None = sha256_file(out)
        shutil.rmtree(staging)
    else:
        unchanged = publish_directory(staging, out, out.with_name(out.name + REPLACED_SUFFIX))
        archive_sha = None
    package_sha = hashlib.sha256(manifest_bytes).hexdigest()
    _LOG.info(
        "[book-ocr] package %s member(s), %s, sha256 %s -> %s",
        len(manifest.members),
        chosen,
        package_sha,
        out,
    )
    return PackageResult(out, manifest, package_sha, archive_sha, unchanged)


def _copy_identity(run_dir: Path, staging: Path) -> DocumentIdentity:
    """Copy the identity the projection published under; it is current after the projection."""
    identity = read_identity(run_dir)
    if identity is None:
        raise ValueError(f"{run_dir} has no identity record after its projection")
    for member, path in ((IDENTITY_MEMBER, identity_path), (ANCHORS_MEMBER, anchors_path)):
        target = staging / member
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path(run_dir).read_bytes())
    return identity


def _manifest(
    run_dir: Path,
    identity: DocumentIdentity,
    files: dict[str, bytes],
    licence: RedistributionClass,
    language: str,
    section_cap: int,
    slug: str | None,
    reference_grammar: Path | None,
    candidate_config: Path | None,
) -> KnowledgePackageManifest:
    config = read_config(run_dir)
    return KnowledgePackageManifest(
        book_ocr_version=project_info().version,
        kn_ontology_version=ontology_info().version,
        contracts=contract_digests(),
        source=PackageSource(
            sha256=config.source.sha256,
            page_count=config.source.page_count,
            run_page_count=len(config.pages),
        ),
        licence=licence,
        language=language,
        run_id=config.run_id,
        captured_at=config.created_at,
        settings=PackageSettings(
            section_cap=section_cap,
            # The projection's own default: the identity's folder name.
            slug=slug or identity.folder_name,
            reference_grammar_sha256=_digest(reference_grammar),
            candidate_config_sha256=_digest(candidate_config),
        ),
        identity=package_identity(identity),
        members=[describe(name, data) for name, data in sorted(files.items())],
    )


def _recorded_language(corpus: Path) -> str:
    spoken = {
        str(json.loads(path.read_bytes())["language"])
        for path in corpus.glob(f"*{SOURCE_METADATA_SUFFIX}")
    }
    if len(spoken) != 1:
        raise ValueError(f"the projection recorded {len(spoken)} languages; pass --language")
    return spoken.pop()


def _digest(path: Path | None) -> str | None:
    return None if path is None else sha256_file(path)


def _write(root: Path, member: str, text: str) -> None:
    path = root / member
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _json(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def _discard(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        os.remove(path)
