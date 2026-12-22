"""Gates G2 to G4 for `bdoc`, `book`, and `bpub`: vectors, conflicts, codecs, and evolution."""

import hashlib
import json
import re

import pytest
from kn_ontology.contracts.key_registry import (
    Allocation,
    Kind,
    Member,
    Negative,
    Positive,
    Registry,
    Value,
)
from kn_ontology.keys import CORE, Identity, KeyErrorDetail, KeySpace, Ledger

from book_ocr.contracts.keys import (
    DOCUMENT_KEY_PATTERN,
    KEYS,
    KINDS,
    MAIN_HISTORY,
    PART_KEY_PATTERN,
    PUBLICATION_KEY_PATTERN,
    REGISTRY,
    document_file_name,
    document_key,
    part_identity,
    publication_identity,
    require_document_key,
    revision_identity,
)
from book_ocr.contracts.registry_file import REGISTRY_FILE
from tests.contracts import key_oracle
from tests.paths import PROJECT_ROOT

# Consumers pin this digest. It moves only when an allocation is added or retired.
SNAPSHOT = "3fad7d540511e53da5e533912631588a8e87617163ce9a85843bbefdd0b44745"
_SOURCE = "a" * 64
_CUT = "b" * 64
_PART = part_identity(_SOURCE, _CUT, "book/chapter-1", 0).text
_BOOK = revision_identity(_PART, "c" * 64).text
_PUB = publication_identity(_PART, MAIN_HISTORY, _BOOK, None).text


def test_the_registry_extends_the_core_in_the_book_ocr_range() -> None:
    assert [(kind.code, kind.label, kind.layout) for kind in KINDS] == [
        (0x100, "bdoc", "P"),
        (0x101, "book", "P"),
        (0x102, "bpub", "P"),
    ]
    assert all(kind.owner == "book-ocr" for kind in KINDS)
    assert REGISTRY.digest == SNAPSHOT
    REGISTRY.verify(CORE, CORE.digest)


def test_the_published_manifest_is_the_pinned_snapshot() -> None:
    """A consumer verifies the file against its pin and derives keys without book-ocr."""
    data = (PROJECT_ROOT / REGISTRY_FILE).read_bytes()
    assert hashlib.sha256(data).hexdigest() == SNAPSHOT
    published = Registry.read(data, SNAPSHOT)
    assert published == REGISTRY
    fields = {"document": _PART, "text_sha256": "c" * 64}
    assert KeySpace(published).derive("book", fields).text == _BOOK
    with pytest.raises(ValueError, match="unverified registry"):
        Registry.read(data + b"\n", SNAPSHOT)


def test_a_second_implementation_reproduces_every_vector() -> None:
    for kind in KINDS:
        assert len(kind.positive) >= 2 and len(kind.negative) >= 2
        for vector in kind.positive:
            found = KEYS.derive(kind.label, KEYS.parse_input(vector.raw))
            assert (found.canonical, found.digest, found.text) == key_oracle.derive(
                kind.label, vector.raw
            )
            assert found.text == vector.key
            assert key_oracle.parse(vector.key) == KEYS.kind(vector.key).label == kind.label
        for refused in kind.negative:
            verdict = (refused.category, refused.stage)
            assert key_oracle.verdict(key_oracle.derive, kind.label, refused.raw) == verdict
            with pytest.raises(KeyErrorDetail) as raised:
                KEYS.derive(kind.label, KEYS.parse_input(refused.raw))
            assert (raised.value.category, raised.value.stage) == verdict


def test_the_field_patterns_accept_exactly_their_own_kind() -> None:
    patterns = {_PART: PART_KEY_PATTERN, _BOOK: DOCUMENT_KEY_PATTERN, _PUB: PUBLICATION_KEY_PATTERN}
    for key, pattern in patterns.items():
        assert [other for other in patterns if re.fullmatch(pattern, other)] == [key]
        # Version and variant bits, and a label over another kind's digits.
        for bad in (key[:17] + "7" + key[18:], key[:21] + "c" + key[22:], key.upper()):
            assert re.fullmatch(pattern, bad) is None
    assert re.fullmatch(DOCUMENT_KEY_PATTERN, "book" + _PART[4:]) is None


@pytest.mark.parametrize(
    ("value", "category"),
    [
        (_PART, "reference.kind"),
        (_PUB, "reference.kind"),
        ("c-0017d8bcaf008c89bc3c23e49219a61d", "reference.kind"),
        ("book" + _PART[4:], "codec.label_kind"),
        ("book-1ff" + _BOOK[8:], "registry.unknown_kind"),
        ("book-800" + _BOOK[8:], "registry.code_range"),
        (_BOOK + ".md", "codec.legacy"),
        ("book-0123456789abcdef-0123456789abcdef.md", "codec.legacy"),
        (_BOOK.upper(), "codec.case"),
        (_BOOK + "\n", "codec.shape"),
        (_BOOK[5:], "codec.shape"),
    ],
)
def test_a_document_reference_refuses_every_other_value(value: str, category: str) -> None:
    with pytest.raises(KeyErrorDetail) as raised:
        require_document_key(value)
    assert raised.value.category == category


def test_the_file_name_adapter_reads_current_names_only() -> None:
    assert document_file_name(_BOOK) == f"{_BOOK}.md"
    assert document_key(f"{_BOOK}.md") == _BOOK
    for name in (
        _BOOK,
        f"corpus/{_BOOK}.md",
        f"{_PART}.md",
        "book-0123456789abcdef-0123456789abcdef.md",
        "fixture.md",
    ):
        with pytest.raises(KeyErrorDetail):
            document_key(name)
    with pytest.raises(KeyErrorDetail):
        document_file_name(_PART)


def test_each_identifying_field_changes_its_key_and_scope_is_kept() -> None:
    parts = {
        part_identity(*fields).text
        for fields in (
            (_SOURCE, _CUT, "book/chapter-1", 0),
            ("d" * 64, _CUT, "book/chapter-1", 0),
            (_SOURCE, "d" * 64, "book/chapter-1", 0),
            (_SOURCE, _CUT, "book/chapter-2", 0),
            (_SOURCE, _CUT, "book/chapter-1", 1),
        )
    }
    assert len(parts) == 5
    # One text in two parts, or in two books, is two documents.
    assert len({revision_identity(part, "c" * 64).text for part in parts}) == 5
    again = publication_identity(_PART, MAIN_HISTORY, _BOOK, _PUB).text
    other = publication_identity(_PART, "book-ocr:draft", _BOOK, None).text
    assert len({_PUB, again, other}) == 3


def test_an_unrelated_allocation_keeps_every_key() -> None:
    """G4: a later snapshot that adds another producer's kind derives the same keys."""
    raw = json.dumps({"label": "x"}, separators=(",", ":"))
    members = (Member(name="label", field_id="other.label", value=Value(type="string")),)
    probe = Kind(
        code=0x400,
        label="other",
        owner="other",
        meaning="An unrelated kind.",
        members=members,
        positive=(Positive(raw=raw, key="other-" + "0" * 32),),
        negative=(Negative(raw="{}", category="absence.required", stage="Input"),),
    )
    allocations = (Allocation(first=0x400, last=0x40F, owner="other"),)
    with pytest.raises(ValueError, match="positive vector mismatch"):
        KeySpace(REGISTRY.extend(probe, allocations=allocations))
    key = _oracle_other(raw)
    probe = probe.model_copy(update={"positive": (Positive(raw=raw, key=key),)})
    wider = KeySpace(REGISTRY.extend(probe, allocations=allocations), history=(REGISTRY,))
    assert wider.registry.digest != REGISTRY.digest
    for kind in KINDS:
        for vector in kind.positive:
            assert wider.derive(kind.label, wider.parse_input(vector.raw)).text == vector.key
    with pytest.raises(ValueError, match="reuse"):
        REGISTRY.extend(KINDS[0])


def _oracle_other(raw: str) -> str:
    codes, required = dict(key_oracle.CODES), dict(key_oracle.REQUIRED)
    key_oracle.CODES["other"], key_oracle.REQUIRED["other"] = 0x400, {"label"}
    try:
        return key_oracle.derive("other", raw)[2]
    finally:
        key_oracle.CODES, key_oracle.REQUIRED = codes, required


def test_a_planted_collision_is_a_conflict_never_a_merge() -> None:
    """G3: one key with other canonical bytes is refused where documents are gathered."""
    ledger = Ledger()
    real = revision_identity(_PART, "c" * 64)
    assert ledger.admit(real) and not ledger.admit(real)
    planted = Identity(b"{}", "0" * 64, real.hash_hex, None, real.text)
    with pytest.raises(KeyErrorDetail) as raised:
        ledger.admit(planted)
    assert raised.value.category == "identity.conflict"
