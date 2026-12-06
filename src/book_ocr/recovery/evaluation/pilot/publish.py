"""Publish accepted pages as an immutable reference with a metadata-only acceptance record.

The record binds each acceptance to the frozen scan, the exact page bytes, and the agent check
on the page when it was accepted, and binds the whole reference to the source, the frozen pilot,
the pre-draft, and every agent-check file.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from book_ocr.contracts.pilot_review import (
    PILOT_ACCEPTANCE_VERSION,
    PILOT_REFERENCE_ACCEPTANCE,
    PilotPageAcceptance,
    PilotReferenceAcceptance,
)
from book_ocr.recovery.evaluation.metrics.reference.transcription import digest_pages
from book_ocr.recovery.evaluation.pilot.agent.check import check_revisions, checks_digest
from book_ocr.recovery.evaluation.pilot.prepare import write_json
from book_ocr.recovery.pipeline.cache import digest_json
from book_ocr.recovery.pipeline.source import sha256_file

if TYPE_CHECKING:
    from book_ocr.recovery.evaluation.pilot.session import Review

REFERENCES_DIRNAME = "references"
ACCEPTANCE_FILENAME = "acceptance.json"


def publish_reference(review: "Review") -> Path:
    """Write the reference under ``references/<digest>``, or verify the identical one there."""
    references = review.root / REFERENCES_DIRNAME
    references.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix=".reference-", dir=references) as directory:
        export = Path(directory) / "reference"
        rows = []
        for entry in review.manifest.pages:
            version = review.revisions(entry.id)[-1]
            revision = review.revision(entry.id, version)
            if not revision.reviewer or not revision.saved_at:
                raise ValueError(f"{entry.id} is missing its reviewer or acceptance time")
            path = export / "pages" / f"{entry.id}.json"
            write_json(path, review.accepted_page(entry.id, revision.page))
            checks = check_revisions(review.root, entry.id)
            rows.append(
                PilotPageAcceptance(
                    pdf_page=entry.number,
                    reviewer=revision.reviewer,
                    accepted_at=revision.saved_at,
                    scan_sha256=entry.scan_sha256,
                    page_sha256=sha256_file(path),
                    revision=version,
                    agent_check=checks[-1] if checks else None,
                )
            )
        evidence = PilotReferenceAcceptance(
            schema_id=PILOT_REFERENCE_ACCEPTANCE,
            schema_version=PILOT_ACCEPTANCE_VERSION,
            source_sha256=review.manifest.source_sha256,
            pilot_sha256=review.manifest.pilot_sha256,
            predraft_sha256=review.manifest.predraft_sha256,
            reference_sha256=digest_pages(export / "pages"),
            agent_check_sha256=checks_digest(review.root),
            pages=rows,
        )
        payload = evidence.model_dump(mode="json")
        write_json(export / ACCEPTANCE_FILENAME, payload)
        target = references / digest_json(payload)
        if not target.exists():
            export.rename(target)
        elif (target / ACCEPTANCE_FILENAME).read_bytes() != (
            export / ACCEPTANCE_FILENAME
        ).read_bytes() or digest_pages(target / "pages") != evidence.reference_sha256:
            raise ValueError(f"existing reference {target} failed checksum validation")
        return target
