"""Advance the publication history of one scan from an explicit earlier state.

The earlier state is what the caller names: the history of an earlier projection or package, or
none for a first publication. It is never looked up in the output directory. What a directory or
package already holds is only compared with the new state, under its lock: a new state that would
drop or fork a published row is refused, so an existing history is never silently reset.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from book_ocr.contracts.keys import MAIN_HISTORY, publication_identity
from book_ocr.contracts.publication import (
    Continuity,
    DocumentPart,
    Publication,
    PublicationHistory,
    history_name,
)
from book_ocr.contracts.segmentation import (
    Segmentation,
    SegmentPart,
    segmentation_bytes,
    segmentation_name,
    segmentation_sha256,
)
from book_ocr.recovery.publication.projection.identity import IdentifiedDocument


class HistoryError(ValueError):
    """A history that cannot be read, or that a new publication would reset or fork."""


@dataclass(frozen=True, slots=True)
class HistoryState:
    """One publication history and the descriptor of every segmentation it names."""

    record: PublicationHistory
    segmentations: Mapping[str, Segmentation] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for digest in sorted({part.segmentation_sha256 for part in self.record.parts}):
            found = self.segmentations.get(digest)
            if found is None:
                raise HistoryError(f"the history names segmentation {digest}, which is missing")
            if segmentation_sha256(found) != digest:
                raise HistoryError(f"segmentation {digest} does not match its digest")
            if found.source_sha256 != self.record.source_sha256:
                raise HistoryError(f"segmentation {digest} describes another source")
        places = {digest: _places(found) for digest, found in self.segmentations.items()}
        for part in self.record.parts:
            if _place(part) not in places[part.segmentation_sha256]:
                raise HistoryError(f"part {part.document} is not in its segmentation")


def parse_history(files: Mapping[str, bytes], name: str) -> HistoryState:
    """The history in ``files[name]`` with its descriptors, which must be canonical bytes."""
    try:
        record = PublicationHistory.model_validate_json(files[name])
        segmentations: dict[str, Segmentation] = {}
        for digest in sorted({part.segmentation_sha256 for part in record.parts}):
            data = files.get(segmentation_name(digest))
            if data is None:
                raise HistoryError(f"the history names segmentation {digest}, which is missing")
            segmentations[digest] = Segmentation.model_validate_json(data)
            if segmentation_bytes(segmentations[digest]) != data:
                raise HistoryError(f"{segmentation_name(digest)} is not in its canonical form")
        return HistoryState(record, segmentations)
    except ValueError as exc:
        raise HistoryError(f"{name}: {exc}") from exc


def read_history(path: Path) -> HistoryState:
    """The history record at ``path``, with the descriptors a projection keeps beside it."""
    if not path.is_file():
        raise HistoryError(f"{path} is not a publication history")
    files = {item.name: item.read_bytes() for item in path.parent.glob("segmentation-*.json")}
    files[path.name] = path.read_bytes()
    return parse_history(files, path.name)


def published_history(out_dir: Path, source_sha256: str) -> HistoryState | None:
    """What ``out_dir`` already holds for this source: the head a publication must extend."""
    path = out_dir / history_name(source_sha256)
    return read_history(path) if path.is_file() else None


def advance(
    previous: HistoryState | None,
    segmentation: Segmentation,
    documents: Sequence[IdentifiedDocument],
    history_id: str | None = None,
) -> HistoryState:
    """``previous`` with ``documents`` published: one new row per part whose text changed."""
    record = previous.record if previous is not None else None
    name = _history_id(record, segmentation.source_sha256, history_id)
    parts = {part.document: part for part in record.parts} if record else {}
    heads = record.heads() if record else {}
    fresh = [document.part for document in documents if document.part.document not in parts]
    current = [_head(name, document, heads.get(document.part.document)) for document in documents]
    published = {row.publication for row in heads.values()}
    return _extended(
        previous,
        segmentation,
        name,
        fresh,
        [row for row in current if row.publication not in published],
        [row.publication for row in current],
    )


def _extended(
    previous: HistoryState | None,
    segmentation: Segmentation,
    history_id: str,
    parts: list[DocumentPart],
    publications: list[Publication],
    current: list[str],
) -> HistoryState:
    """``previous`` with the new ``parts`` and ``publications`` appended to its rows."""
    digest = segmentation_sha256(segmentation)
    continuity: list[Continuity] = []
    segmentations = {digest: segmentation}
    if previous is not None:
        old = previous.record
        continuity = [*old.continuity, *_continuity(previous, segmentation, parts)]
        parts = [*old.parts, *parts]
        publications = [*old.publications, *publications]
        segmentations = {**previous.segmentations, **segmentations}
    record = PublicationHistory(
        source_sha256=segmentation.source_sha256,
        history_id=history_id,
        segmentation_sha256=digest,
        parts=parts,
        publications=publications,
        continuity=continuity,
        current=current,
    )
    return HistoryState(record, segmentations)


def require_extension(published: HistoryState | None, new: HistoryState, where: Path) -> None:
    """Refuse ``new`` unless every row ``where`` already publishes is still in it."""
    if published is None:
        return
    old, record = published.record, new.record
    if old.source_sha256 != record.source_sha256:
        raise HistoryError(f"{where} holds the history of another source; choose another path")
    if old.history_id != record.history_id:
        raise HistoryError(
            f"{where} holds the history {old.history_id!r}; publish {record.history_id!r} "
            "somewhere else"
        )
    if not {row.publication for row in old.publications} <= {
        row.publication for row in record.publications
    }:
        raise HistoryError(
            f"{where} already holds a publication history that this one does not continue; "
            "name it as the previous history (--history)"
        )


def _history_id(
    before: PublicationHistory | None, source_sha256: str, requested: str | None
) -> str:
    if before is None:
        return requested or MAIN_HISTORY
    if before.source_sha256 != source_sha256:
        raise HistoryError("the previous history belongs to another source PDF")
    if requested is not None and requested != before.history_id:
        raise HistoryError(
            f"the previous history is {before.history_id!r}, not {requested!r}; "
            "an independent history starts without a previous one"
        )
    return before.history_id


def _head(history_id: str, document: IdentifiedDocument, head: Publication | None) -> Publication:
    """The part's head when it already holds this text, else the publication that follows it."""
    if head is not None and head.revision == document.doc_id:
        return head
    key, previous = document.part.document, head.publication if head else None
    return Publication(
        publication=publication_identity(key, history_id, document.doc_id, previous).text,
        document=key,
        revision=document.doc_id,
        text_sha256=document.text_sha256,
        previous=previous,
    )


def _continuity(
    previous: HistoryState, segmentation: Segmentation, fresh: Sequence[DocumentPart]
) -> list[Continuity]:
    """Each new part with the parts of the previous segmentation that hold its blocks."""
    digest = previous.record.segmentation_sha256
    earlier = _places(previous.segmentations[digest])
    holders: dict[str, list[tuple[DocumentPart, SegmentPart]]] = {}
    for old in previous.record.parts:
        if old.segmentation_sha256 == digest:
            row = earlier[_place(old)]
            for block in _blocks(row):
                holders.setdefault(block, []).append((old, row))
    places = _places(segmentation)
    rows: list[Continuity] = []
    for part in fresh:
        new = places[_place(part)]
        found = {old.document: row for block in _blocks(new) for old, row in holders.get(block, [])}
        rows.extend(
            Continuity(
                document=part.document,
                continues=key,
                relation="same-blocks" if row.runs == new.runs else "shares-blocks",
            )
            for key, row in found.items()
        )
    return rows


def _blocks(part: SegmentPart) -> dict[str, None]:
    """The part's blocks once each, in reading order."""
    return dict.fromkeys(block for run in part.runs for block in run.blocks)


def _place(part: DocumentPart) -> tuple[str, int]:
    return part.node_id, part.part_index


def _places(segmentation: Segmentation) -> dict[tuple[str, int], SegmentPart]:
    return {(row.node_id, row.part_index): row for row in segmentation.parts}
