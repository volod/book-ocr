"""Identify one recovered run: its text key, its bibliographic fields, and its citation.

`identify_run` reads the run's resolved blocks and structure, writes the identity and anchors
records, and returns them. A second call on an unchanged run writes the same bytes. A record
whose inputs changed is recomputed, and its earlier citation stays as an alias. The values of a
current agent proposal that the citation does not carry are listed among the rejected. A merged
run is identified from its own pages; its merge plan names the inputs it derives from.
"""

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from book_ocr.contracts.identity import (
    ContentAnchors,
    DerivedFrom,
    DocumentIdentity,
    IdentityScan,
    identity_level,
)
from book_ocr.contracts.multiscan import MergePlan
from book_ocr.recovery.document.structure.io import structure_path
from book_ocr.recovery.identity.assist.report import proposal_findings
from book_ocr.recovery.identity.cite import citation, folder_name, scan_checksum
from book_ocr.recovery.identity.fields.read import FieldOptions, read_fields
from book_ocr.recovery.identity.pages import (
    first_heading,
    reliable_pages,
    repeated_pages,
    unmarked_text,
)
from book_ocr.recovery.identity.record import read_identity, write_identity
from book_ocr.recovery.identity.textkey import anchor_hex, anchor_set, text_key
from book_ocr.recovery.multiscan.plan import merged_plan
from book_ocr.recovery.multiscan.ranges import printed_ranges
from book_ocr.recovery.publication.projection.language import detect_language
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.publication.vault.types import BookLoad

STRUCTURE_INPUT = "structure_sha256"
TEXT_INPUT = "text_sha256"


@dataclass(frozen=True, slots=True)
class IdentifyOptions:
    """The language to record, and the local model that may propose fields."""

    language: str | None = None
    fields: FieldOptions = field(default_factory=FieldOptions)


@dataclass(frozen=True, slots=True)
class Identified:
    identity: DocumentIdentity
    anchors: ContentAnchors
    changed: bool


def identify_run(
    run_dir: Path, options: IdentifyOptions | None = None, loaded: BookLoad | None = None
) -> Identified:
    """Compute and write the run's identity; ``changed`` is False when nothing moved.

    ``loaded`` is the run as `load_book` reads it, when the caller already holds it.
    """
    opts = options or IdentifyOptions()
    loaded = loaded or load_book(run_dir)
    repeats = repeated_pages(loaded)
    pages = reliable_pages(loaded, repeats)
    found = anchor_set(pages)
    printed = {page.pdf_page: page.printed for page in loaded.structure.pages}
    key = text_key(found, printed)
    language = opts.language or detect_language(" ".join(w for p in pages for w in p.words))
    read = read_fields(run_dir, loaded, language, opts.fields)
    proposed, proposal_input = proposal_findings(run_dir, loaded, read.bibliographic)
    source = loaded.config.source.sha256
    checksum = scan_checksum(source)
    heading = first_heading(loaded.blocks, loaded.structure.contents_pages)
    cited = citation(read.bibliographic, key, heading, checksum)
    previous = read_identity(run_dir)
    plan = merged_plan(run_dir, source)
    identity = DocumentIdentity(
        run_id=loaded.config.run_id,
        source_sha256=source,
        citation=cited,
        level=identity_level(read.bibliographic, key),
        folder_name=folder_name(read.bibliographic, loaded.pdf.name, checksum),
        first_heading=heading,
        bibliographic=read.bibliographic,
        rejected=[*read.rejected, *proposed],
        text_key=key,
        scan=_scan(loaded, checksum, len(repeats), merged=plan is not None),
        derived_from=_derived_from(plan),
        aliases=_aliases(previous, cited),
        inputs=input_digests(run_dir, loaded) | read.inputs | proposal_input,
    )
    anchors = ContentAnchors(
        source_sha256=source,
        shingle_words=key.shingle_words,
        sample_rate=key.sample_rate,
        anchors=sorted(anchor_hex(value) for value in found.anchors),
    )
    changed = previous != identity
    write_identity(run_dir, identity, anchors)
    return Identified(identity, anchors, changed)


def input_digests(run_dir: Path, loaded: BookLoad) -> dict[str, str]:
    """Digests of the structure and the resolved text an identity was computed from."""
    text = hashlib.sha256()
    for block in loaded.blocks:
        text.update(f"{block.block_id}\t{block.kind}\t{unmarked_text(block)}\n".encode())
    structure = hashlib.sha256(structure_path(run_dir).read_bytes()).hexdigest()
    return {STRUCTURE_INPUT: structure, TEXT_INPUT: text.hexdigest()}


def _scan(loaded: BookLoad, checksum: str, repeated: int, *, merged: bool) -> IdentityScan:
    return IdentityScan(
        source_sha256=loaded.config.source.sha256,
        checksum=checksum,
        merged=merged,
        pdf_pages=len(loaded.config.pages),
        printed=printed_ranges(loaded.structure.pages),
        repeated_pages=repeated,
    )


def _derived_from(plan: MergePlan | None) -> list[DerivedFrom]:
    """The citation and source digest of each input of a merge, in input order."""
    if plan is None:
        return []
    return [
        DerivedFrom(citation=item.citation, source_sha256=item.source_sha256)
        for item in plan.inputs
    ]


def _aliases(previous: DocumentIdentity | None, cited: str) -> list[str]:
    if previous is None:
        return []
    aliases = list(previous.aliases)
    if previous.citation != cited and previous.citation not in aliases:
        aliases.append(previous.citation)
    return [alias for alias in aliases if alias != cited]
