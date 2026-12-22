"""The publication history refuses a key, a chain, or a head that its rows do not support."""

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from book_ocr.contracts.keys import (
    MAIN_HISTORY,
    part_identity,
    publication_identity,
    revision_identity,
)
from book_ocr.contracts.publication import PublicationHistory

_SOURCE = "a" * 64
_CUT, _OTHER_CUT = "b" * 64, "c" * 64
_TEXTS = {"first": "1" * 64, "second": "2" * 64}

type _Payload = dict[str, list[dict[str, object]]]


def _part(cut: str, node_id: str) -> dict[str, object]:
    key = part_identity(_SOURCE, cut, node_id, 0).text
    return {"document": key, "segmentation_sha256": cut, "node_id": node_id, "part_index": 0}


def _publication(
    part: dict[str, object],
    text: str,
    previous: str | None = None,
    history: str = MAIN_HISTORY,
) -> dict[str, object]:
    document = str(part["document"])
    revision = revision_identity(document, _TEXTS[text]).text
    return {
        "publication": publication_identity(document, history, revision, previous).text,
        "document": document,
        "revision": revision,
        "text_sha256": _TEXTS[text],
        "previous": previous,
    }


_A, _B = _part(_CUT, "book/chapter-1"), _part(_CUT, "book/chapter-2")
_NEW = _part(_OTHER_CUT, "book/chapter-1")
_A1 = _publication(_A, "first")
_A2 = _publication(_A, "second", str(_A1["publication"]))
_A3 = _publication(_A, "first", str(_A2["publication"]))
_B1 = _publication(_B, "first")


def _payload() -> _Payload:
    payload: dict[str, object] = {
        "source_sha256": _SOURCE,
        "history_id": MAIN_HISTORY,
        "segmentation_sha256": _CUT,
        "parts": [_A, _B],
        "publications": [_A1, _A2, _B1, _A3],
        "current": [_A3["publication"], _B1["publication"]],
    }
    return payload  # type: ignore[return-value]


def test_a_restored_text_is_a_third_publication_of_two_revisions() -> None:
    record = PublicationHistory.model_validate(_payload())
    chain = [row for row in record.publications if row.document == _A["document"]]
    assert len({row.revision for row in chain}) == 2
    assert len({row.publication for row in chain}) == 3
    assert [row.previous for row in chain] == [None, chain[0].publication, chain[1].publication]
    assert record.heads()[str(_A["document"])] == chain[2]
    assert record.current_publications() == [chain[2], record.publications[2]]


def _fork(payload: _Payload) -> None:
    payload["publications"] += [_publication(_B, "second", str(_B1["publication"]))]
    payload["publications"] += [_publication(_B, "first", str(_B1["publication"]))]


def _foreign_predecessor(payload: _Payload) -> None:
    payload["publications"] += [_publication(_B, "second", str(_A3["publication"]))]


def _other_history(payload: _Payload) -> None:
    payload["publications"][2] = _publication(_B, "first", history="example:draft")


def _second_root(payload: _Payload) -> None:
    payload["publications"] += [_publication(_B, "second")]


def _missing_predecessor(payload: _Payload) -> None:
    payload["publications"].pop(1)


def _other_parts_revision(payload: _Payload) -> None:
    payload["publications"][2]["revision"] = _A1["revision"]


def _unrooted_part(payload: _Payload) -> None:
    payload["publications"].pop(2)
    payload["current"].pop(1)


def _stale_current(payload: _Payload) -> None:
    payload["current"][0] = _A1["publication"]  # type: ignore[call-overload]


def _wrong_place(payload: _Payload) -> None:
    payload["parts"][1]["part_index"] = 1


def _same_segmentation_continuity(payload: _Payload) -> None:
    row = {"document": _B["document"], "continues": _A["document"], "relation": "shares-blocks"}
    payload["continuity"] = [row]


def _unknown_continuity(payload: _Payload) -> None:
    row = {"document": _NEW["document"], "continues": _A["document"], "relation": "same-blocks"}
    payload["continuity"] = [row]


def _mixed_segmentation(payload: _Payload) -> None:
    fresh = _publication(_NEW, "first")
    payload["parts"].append(_NEW)
    payload["publications"].append(fresh)
    payload["current"].append(fresh["publication"])  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (_fork, "two publications claim the predecessor"),
        (_foreign_predecessor, "a predecessor from another part"),
        (_other_history, "does not match its recipe in book-ocr:main"),
        (_second_root, "two first publications"),
        (_missing_predecessor, "a predecessor this history does not hold"),
        (_other_parts_revision, "does not belong to part"),
        (_unrooted_part, "has a first publication"),
        (_stale_current, "is not the head of its part"),
        (_wrong_place, "does not match its recipe"),
        (_same_segmentation_continuity, "an earlier segmentation's part"),
        (_unknown_continuity, "names a part this history does not hold"),
        (_mixed_segmentation, "belongs to another segmentation"),
    ],
)
def test_an_unsupported_history_is_refused(
    change: Callable[[_Payload], None], message: str
) -> None:
    payload = _payload()
    for name in ("parts", "publications"):
        payload[name] = [dict(row) for row in payload[name]]
    payload["current"] = list(payload["current"])
    change(payload)
    with pytest.raises(ValidationError, match=message):
        PublicationHistory.model_validate(payload)


@pytest.mark.parametrize("field", ["publication", "document", "revision", "previous"])
def test_each_key_field_refuses_another_kind(field: str) -> None:
    payload = _payload()
    rows = [dict(row) for row in payload["publications"]]
    wrong = {"publication": "revision", "document": "revision", "revision": "document"}
    rows[1][field] = rows[1][wrong.get(field, "revision")]
    payload["publications"] = rows
    with pytest.raises(ValidationError, match=f"{field}\\n.*match pattern"):
        PublicationHistory.model_validate(payload)
