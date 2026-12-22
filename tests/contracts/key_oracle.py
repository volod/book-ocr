"""A second, separate implementation of book-ocr's three key recipes. No product imports.

It follows the identifier specification's text: validate, encode, hash, and pack by bit string.
"""

import hashlib
import json
import re
from collections.abc import Callable

CODES = {"bdoc": 0x100, "book": 0x101, "bpub": 0x102}
REQUIRED = {
    "bdoc": {"source_sha256", "segmentation_sha256", "node_id", "part_index"},
    "book": {"document", "text_sha256"},
    "bpub": {"document", "history_id", "revision"},
}
OPTIONAL = {"bpub": {"previous"}}
TARGETS = {
    "book": {"document": "bdoc"},
    "bpub": {"document": "bdoc", "revision": "book", "previous": "bpub"},
}
STAGES = {"codec": "Codec", "registry": "Registry", "reference": "Reference"}
MAX_INTEGER = 2**53 - 1


class Refused(Exception):
    @property
    def verdict(self) -> tuple[str, str]:
        category = str(self)
        return category, STAGES.get(category.split(".")[0], "Input")


def _need(condition: object, category: str) -> None:
    if not condition:
        raise Refused(category)


def parse(key: str) -> str:
    """The label of a well-formed book-ocr key."""
    _need(not key.endswith(".md"), "codec.legacy")
    _need(not re.fullmatch(r"(?:[crq]-[0-9a-f]{16}|(?:\w+-)?[0-9a-f]{64})", key), "codec.legacy")
    _need(key == key.lower(), "codec.case")
    found = re.fullmatch(r"([a-z][a-z0-9]{0,11})-([0-9a-f]{32})", key)
    _need(found, "codec.shape")
    assert found is not None
    label, digits = found.groups()
    code = int(digits[:3], 16)
    _need(0 < code < 0x800, "registry.code_range")
    _need(code in CODES.values(), "registry.unknown_kind")
    _need(digits[12] == "8", "codec.version")
    _need(digits[16] in "89ab", "codec.variant")
    _need(CODES.get(label) == code, "codec.label_kind")
    return label


def _pairs(rows: list[tuple[str, object]]) -> dict[str, object]:
    _need(len(dict(rows)) == len(rows), "shape.duplicate")
    return dict(rows)


def _scalar(label: str, name: str, value: object) -> None:
    _need(not isinstance(value, float), "type.float")
    if name == "part_index":
        _need(type(value) is int, "type.boolean_integer")
        assert isinstance(value, int)
        _need(abs(value) <= MAX_INTEGER, "type.integer_range")
        return
    _need(isinstance(value, str), "type.union")
    assert isinstance(value, str)
    _need("\0" not in value, "string.nul")
    if name.endswith("_sha256"):
        _need(re.fullmatch("[0-9a-f]{64}", value), "type.union")
    target = TARGETS.get(label, {}).get(name)
    if target is not None:
        _need(parse(value) == target, "reference.kind")


def derive(label: str, raw: str) -> tuple[bytes, str, str]:
    """The canonical bytes, identity digest, and text key of one JSON input."""
    row = json.loads(raw, object_pairs_hook=_pairs)
    allowed = REQUIRED[label] | OPTIONAL.get(label, set())
    _need(set(row) <= allowed, "shape.undeclared")
    row = {name: value for name, value in row.items() if value is not None}
    _need(REQUIRED[label] <= set(row), "absence.required")
    for name, value in row.items():
        _scalar(label, name, value)
    parts = [f"{json.dumps(name)}:{json.dumps(row[name])}" for name in sorted(row)]
    canonical = ("{" + ",".join(parts) + "}").encode("ascii")
    digest = hashlib.sha256(canonical).digest()
    code = CODES[label]
    hashed = hashlib.sha256(b"kn-key/v1\x00" + bytes((code >> 8, code & 255)) + digest).digest()
    stream = "".join(f"{byte:08b}" for byte in hashed)
    bits = f"{code:012b}{stream[:36]}1000{stream[36:48]}10{stream[48:110]}"
    return canonical, digest.hex(), f"{label}-{int(bits, 2):032x}"


def verdict(call: Callable[..., object], *args: object) -> tuple[str, str]:
    """The stable rejection category and stage of a refused call."""
    try:
        call(*args)
    except Refused as refused:
        return refused.verdict
    raise AssertionError("accepted")
