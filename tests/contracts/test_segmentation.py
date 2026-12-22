"""The segmentation descriptor: one canonical form, and only the assignment of blocks in it."""

import hashlib
import json

import pytest
from pydantic import ValidationError

from book_ocr.contracts.segmentation import (
    Segmentation,
    SegmentPart,
    SegmentRun,
    segmentation_bytes,
    segmentation_name,
    segmentation_sha256,
)

_SOURCE = "a" * 64


def _descriptor(*blocks: list[str]) -> Segmentation:
    return Segmentation(
        source_sha256=_SOURCE,
        parts=[
            SegmentPart(node_id="book/chapter-1", part_index=index, runs=[SegmentRun(blocks=row)])
            for index, row in enumerate(blocks)
        ],
    )


def test_the_digest_covers_the_exact_canonical_bytes() -> None:
    record = _descriptor(["p0001-b0001"])
    data = segmentation_bytes(record)
    assert data == (
        b'{"derivation":"book-ocr.section-parts/1","kind":"book-ocr-segmentation","parts":'
        b'[{"node_id":"book/chapter-1","part_index":0,"runs":[{"blocks":["p0001-b0001"]}]}],'
        b'"schema_id":"book-ocr.segmentation","schema_version":"1.0.0","source_sha256":"'
        + _SOURCE.encode()
        + b'"}\n'
    )
    assert segmentation_sha256(record) == hashlib.sha256(data).hexdigest()
    assert segmentation_name(segmentation_sha256(record)).startswith("segmentation-")
    assert Segmentation.model_validate_json(data) == record


def test_moving_one_block_or_one_boundary_is_another_segmentation() -> None:
    whole = _descriptor(["p0001-b0001", "p0001-b0002"])
    split = _descriptor(["p0001-b0001"], ["p0001-b0002"])
    cuts = [
        Segmentation(
            source_sha256=_SOURCE,
            parts=[
                SegmentPart(
                    node_id="book",
                    part_index=0,
                    runs=[SegmentRun(blocks=["p0001-b0001"], char_start=0, char_end=end)],
                )
            ],
        )
        for end in (10, 11)
    ]
    assert len({segmentation_sha256(row) for row in (whole, split, *cuts)}) == 4


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"part_index": 1}, "count from zero"),
        ({"runs": [{"blocks": ["b"], "char_start": 1}]}, "both ends"),
        ({"runs": [{"blocks": ["b"], "char_start": 3, "char_end": 3}]}, "empty"),
        ({"citation": "A. Author"}, "Extra inputs"),
    ],
)
def test_a_malformed_descriptor_is_refused(change: dict[str, object], message: str) -> None:
    payload = json.loads(segmentation_bytes(_descriptor(["p0001-b0001"])))
    payload["parts"][0].update(change)
    with pytest.raises(ValidationError, match=message):
        Segmentation.model_validate_json(json.dumps(payload))
