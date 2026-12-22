"""book-ocr's content keys: its registered kinds, their recipes, and their file-name codec.

kn-ontology defines the scheme and derives every key. This module registers three kinds in
book-ocr's code range and projects identifying fields into their recipes:

- `bdoc`, a document part: one content part of one scan under one segmentation;
- `book`, a document revision: one exact published text of a part;
- `bpub`, a publication: one occurrence of a revision in a named history of its part.

A reference carries the key. The key plus `.md` is a file name, which only `document_key` reads.
A changed recipe is a new kind with a new code and label, never an edit here.
"""

import json
from typing import Final

from kn_ontology.contracts.key_registry import Kind, Member, Negative, Positive, Registry, Value
from kn_ontology.keys import CORE, Identity, KeyErrorDetail, KeySpace

OWNER: Final = "book-ocr"
PART_KIND: Final = "bdoc"
REVISION_KIND: Final = "book"
PUBLICATION_KIND: Final = "bpub"
_CODES: Final = {PART_KIND: 0x100, REVISION_KIND: 0x101, PUBLICATION_KIND: 0x102}
# The registered history every part starts in. Another independent history needs its own id.
MAIN_HISTORY: Final = "book-ocr:main"
DOCUMENT_SUFFIX: Final = ".md"

_STRING = Value(type="string")
_DIGEST = Value(type="digest")
_PART = Value(type="reference", accepts=(PART_KIND,))
_REVISION = Value(type="reference", accepts=(REVISION_KIND,))
_PUBLICATION = Value(type="reference", accepts=(PUBLICATION_KIND,))

# Reviewed production vectors. `tests/contracts/key_oracle.py` derives each one separately.
_PART_FIELDS: Final[dict[str, object]] = {
    "source_sha256": "b763a4d1a88d6e9f5f70aa5f94bd8ff40c49c23669c0bcafa5d023d7c9320d76",
    "segmentation_sha256": "1" * 64,
    "node_id": "book/chapter-1",
    "part_index": 0,
}
_PART_KEY: Final = "bdoc-100f0b8919588ec6be8859395a42cda6"
_LATER_PART: Final = {
    **_PART_FIELDS,
    "node_id": "book/\u0440\u043e\u0437\u0434\u0456\u043b-2",
    "part_index": 3,
}
_REVISION_FIELDS: Final[dict[str, object]] = {"document": _PART_KEY, "text_sha256": "2" * 64}
_REVISION_KEY: Final = "book-101a38de5dd0892fac8dfc3d5cad105c"
_LATER_REVISION_KEY: Final = "book-101ab0f39f8485cb93538a72568a4106"
_PUBLICATION_FIELDS: Final[dict[str, object]] = {
    "document": _PART_KEY,
    "history_id": MAIN_HISTORY,
    "revision": _REVISION_KEY,
}
_PUBLICATION_KEY: Final = "bpub-102a3a7fee4985d0be0680d385255fb3"

type _Vectors = tuple[tuple[dict[str, object], str], ...]
type _Refusals = tuple[tuple[dict[str, object], str, str], ...]


def _member(name: str, value: Value, *, required: bool = True) -> Member:
    return Member(name=name, field_id=f"book_ocr.{name}", value=value, required=required)


def _raw(fields: dict[str, object]) -> str:
    return json.dumps(fields, sort_keys=True, separators=(",", ":"))


def _kind(
    label: str, meaning: str, members: tuple[Member, ...], positive: _Vectors, negative: _Refusals
) -> Kind:
    return Kind(
        code=_CODES[label],
        label=label,
        owner=OWNER,
        meaning=meaning,
        members=members,
        positive=tuple(Positive(raw=_raw(fields), key=key) for fields, key in positive),
        negative=tuple(
            Negative.model_validate({"raw": _raw(fields), "category": category, "stage": stage})
            for fields, category, stage in negative
        ),
    )


def _without(fields: dict[str, object], name: str) -> dict[str, object]:
    return {key: value for key, value in fields.items() if key != name}


KINDS: Final = (
    _kind(
        PART_KIND,
        "One content part of one scan under one segmentation.",
        (
            _member("source_sha256", _DIGEST),
            _member("segmentation_sha256", _DIGEST),
            _member("node_id", _STRING),
            _member("part_index", Value(type="integer")),
        ),
        (
            (_PART_FIELDS, _PART_KEY),
            (_LATER_PART, "bdoc-100797778d1188c28d2dd46a04fc9bfa"),
        ),
        (
            (_without(_PART_FIELDS, "segmentation_sha256"), "absence.required", "Input"),
            ({**_PART_FIELDS, "citation": "A. Author. A Book."}, "shape.undeclared", "Input"),
            ({**_PART_FIELDS, "part_index": True}, "type.boolean_integer", "Input"),
        ),
    ),
    _kind(
        REVISION_KIND,
        "One exact published text of one document part.",
        (_member("document", _PART), _member("text_sha256", _DIGEST)),
        (
            (_REVISION_FIELDS, _REVISION_KEY),
            ({**_REVISION_FIELDS, "text_sha256": "3" * 64}, _LATER_REVISION_KEY),
        ),
        (
            (_without(_REVISION_FIELDS, "text_sha256"), "absence.required", "Input"),
            ({**_REVISION_FIELDS, "document": _REVISION_KEY}, "reference.kind", "Reference"),
            (
                {**_REVISION_FIELDS, "document": "book-0123456789abcdef-0123456789abcdef.md"},
                "codec.legacy",
                "Codec",
            ),
        ),
    ),
    _kind(
        PUBLICATION_KIND,
        "One occurrence of a revision in a named history of its document part.",
        (
            _member("document", _PART),
            _member("history_id", _STRING),
            _member("revision", _REVISION),
            _member("previous", _PUBLICATION, required=False),
        ),
        (
            (_PUBLICATION_FIELDS, _PUBLICATION_KEY),
            (
                {
                    **_PUBLICATION_FIELDS,
                    "revision": _LATER_REVISION_KEY,
                    "previous": _PUBLICATION_KEY,
                },
                "bpub-1026a39938458788bc7909d5915ac159",
            ),
        ),
        (
            (_without(_PUBLICATION_FIELDS, "history_id"), "absence.required", "Input"),
            ({**_PUBLICATION_FIELDS, "revision": _PART_KEY}, "reference.kind", "Reference"),
            ({**_PUBLICATION_FIELDS, "previous": _REVISION_KEY}, "reference.kind", "Reference"),
        ),
    ),
)

# The merged allocation snapshot. Artifacts pin its digest; building the key space replays every
# vector and refuses a kind that conflicts with a kn-ontology allocation.
REGISTRY: Final[Registry] = CORE.extend(*KINDS)
KEYS: Final = KeySpace(REGISTRY)


def key_pattern(*labels: str) -> str:
    """The schema pattern of a field that accepts keys of exactly these book-ocr kinds."""
    alternatives = "|".join(
        f"{label}-{_CODES[label]:03x}[0-9a-f]{{9}}8[0-9a-f]{{3}}[89ab][0-9a-f]{{15}}"
        for label in labels
    )
    return f"^(?:{alternatives})$"


PART_KEY_PATTERN: Final = key_pattern(PART_KIND)
DOCUMENT_KEY_PATTERN: Final = key_pattern(REVISION_KIND)
PUBLICATION_KEY_PATTERN: Final = key_pattern(PUBLICATION_KIND)


def part_identity(
    source_sha256: str, segmentation_sha256: str, node_id: str, part_index: int
) -> Identity:
    """Recipe `bdoc`: the scan, its segmentation, and the part's place in it."""
    return KEYS.derive(
        PART_KIND,
        {
            "source_sha256": source_sha256,
            "segmentation_sha256": segmentation_sha256,
            "node_id": node_id,
            "part_index": part_index,
        },
    )


def revision_identity(document: str, text_sha256: str) -> Identity:
    """Recipe `book`: the part and the SHA-256 of its exact published bytes."""
    return KEYS.derive(REVISION_KIND, {"document": document, "text_sha256": text_sha256})


def publication_identity(
    document: str, history_id: str, revision: str, previous: str | None
) -> Identity:
    """Recipe `bpub`: a revision's place after ``previous`` in one named history of its part."""
    return KEYS.derive(
        PUBLICATION_KIND,
        {
            "document": document,
            "history_id": history_id,
            "revision": revision,
            "previous": previous,
        },
    )


def require_document_key(value: object) -> str:
    """``value`` as a document key. Another kind, a file name, or a legacy id is refused."""
    return KEYS.reference(_REVISION, value)


def document_file_name(key: str) -> str:
    """The file that holds the document ``key`` names."""
    return require_document_key(key) + DOCUMENT_SUFFIX


def document_key(file_name: str) -> str:
    """The document key a current file name carries. A path or a `2.x` name is refused."""
    if not file_name.endswith(DOCUMENT_SUFFIX):
        raise KeyErrorDetail("codec.shape")
    return require_document_key(file_name.removesuffix(DOCUMENT_SUFFIX))
