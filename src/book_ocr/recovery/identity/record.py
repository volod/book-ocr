"""Where a run keeps its identity and anchors, and reading and writing them."""

import json
from pathlib import Path

from book_ocr.contracts.identity import ContentAnchors, DocumentIdentity
from book_ocr.recovery.identity.constants import ANCHORS_FILENAME, IDENTITY_FILENAME
from book_ocr.recovery.pipeline.constants import METADATA_DIRNAME


def identity_path(run_dir: Path) -> Path:
    return run_dir / METADATA_DIRNAME / IDENTITY_FILENAME


def anchors_path(run_dir: Path) -> Path:
    return run_dir / METADATA_DIRNAME / ANCHORS_FILENAME


def read_identity(run_dir: Path) -> DocumentIdentity | None:
    """The run's identity record, or None when it was never identified."""
    path = identity_path(run_dir)
    if not path.is_file():
        return None
    return DocumentIdentity.model_validate_json(path.read_text(encoding="utf-8"))


def read_anchors(run_dir: Path) -> frozenset[int]:
    """The run's anchor hashes; empty when the run has no anchors record."""
    path = anchors_path(run_dir)
    if not path.is_file():
        return frozenset()
    record = ContentAnchors.model_validate_json(path.read_text(encoding="utf-8"))
    return frozenset(int(anchor, 16) for anchor in record.anchors)


def write_identity(run_dir: Path, identity: DocumentIdentity, anchors: ContentAnchors) -> None:
    """Write both records; the bytes repeat for the same records."""
    _write(anchors_path(run_dir), anchors.model_dump(mode="json"))
    _write(identity_path(run_dir), identity.model_dump(mode="json"))


def _write(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_text(text, encoding="utf-8")
    partial.replace(path)
