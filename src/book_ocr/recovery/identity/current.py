"""The identity a publication carries: the run's record when it is current, else a new one.

Publication (`publication/published.py`) names the book by the run's identity record. A record
is current when it describes this source and was computed from the structure, resolved text,
and declarations the run holds now. Otherwise publication identifies
the run again with the local rules, as `book-ocr identify` without a model does; the language the
record already names is kept, and declared values survive because they are read again.
"""

import logging
from pathlib import Path

from book_ocr.contracts.identity import DocumentIdentity
from book_ocr.recovery.identity.fields.declared import declarations_digest
from book_ocr.recovery.identity.fields.read import DECLARED_INPUT
from book_ocr.recovery.identity.identify import IdentifyOptions, identify_run, input_digests
from book_ocr.recovery.identity.record import anchors_path, read_identity
from book_ocr.recovery.publication.vault.types import BookLoad

_LOG = logging.getLogger(__name__)


def current_identity(run_dir: Path, loaded: BookLoad) -> DocumentIdentity:
    """The run's identity record, recomputed first when it is missing or stale."""
    previous = read_identity(run_dir)
    if previous is not None and is_current(run_dir, loaded, previous):
        return previous
    language = previous.bibliographic.language if previous is not None else None
    identity = identify_run(run_dir, IdentifyOptions(language=language), loaded).identity
    state = "stale" if previous is not None else "missing"
    _LOG.info("[book-ocr] identity was %s; citation: %s", state, identity.citation)
    return identity


def is_current(run_dir: Path, loaded: BookLoad, identity: DocumentIdentity) -> bool:
    """True when the record describes this source and the inputs the run holds now."""
    if identity.source_sha256 != loaded.config.source.sha256:
        return False
    if not anchors_path(run_dir).is_file():
        return False
    digests = input_digests(run_dir, loaded)
    if any(identity.inputs.get(name) != value for name, value in digests.items()):
        return False
    return identity.inputs.get(DECLARED_INPUT) == declarations_digest(run_dir)
