"""Compare every migrated record with the pre-move output on both planted books."""

import hashlib
import json
from pathlib import Path
from typing import Any

from tests.helpers.ontology_capture import capture, prepare
from tests.paths import PROJECT_ROOT

_OLD_VERSIONS = {
    "book-ocr.ontology": "1.1.0",
    "book-ocr.term-candidates": "1.0.0",
    "book-ocr.taxonomy-mappings": "1.0.0",
    "book-ocr.knowledge-graph": "1.1.0",
    "book-ocr.corpus-graph": "1.0.0",
}
_SNAPSHOT = PROJECT_ROOT / "tests/fixtures/ontology/pre-move-record-digests.json"


def normalize_old(value: Any) -> Any:
    """Apply only the approved wire-format changes to a pre-move record."""
    if isinstance(value, list):
        return [normalize_old(item) for item in value]
    if not isinstance(value, dict):
        return value
    row = {name: normalize_old(item) for name, item in value.items()}
    if {"role", "method", "doc_id", "char_start", "char_end", "vault_anchor"} <= row.keys():
        row["locators"] = [
            {"kind": "page", "page": row.pop("pdf_page"), "block_id": row.pop("block_id")},
            {"kind": "note", "file": row.pop("vault_file"), "anchor": row.pop("vault_anchor")},
        ]
    if {"concept_id", "sources", "locators"} <= row.keys():
        locators = row.pop("locators")
        row["sources"] = [
            {"kind": kind, "locators": locators} if kind == "index" else {"kind": kind}
            for kind in row["sources"]
        ]
        assert not locators or any(source["kind"] == "index" for source in row["sources"])
    if (identity := row.get("schema_id")) in _OLD_VERSIONS:
        assert row["schema_version"] == _OLD_VERSIONS[identity]
        row["schema_id"] = identity.replace("book-ocr.", "kn-ontology.", 1)
        row["schema_version"] = "1.0.0"
    return row


def record_digest(record: dict[str, object]) -> str:
    data = json.dumps(record, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def test_published_records_equal_the_normalized_pre_move_capture(tmp_path: Path) -> None:
    output = tmp_path / "output"
    capture(output, *prepare(tmp_path / "inputs"))
    expected = json.loads(_SNAPSHOT.read_bytes())
    actual = {}
    for path in output.rglob("*.json"):
        record = json.loads(path.read_bytes())
        if str(record.get("schema_id", "")).startswith("kn-ontology."):
            actual[path.relative_to(output).as_posix()] = record_digest(record)
    assert actual == expected
    flag_ids = {
        "left": "lex-2a5a8021230b9b296aebfceadc0ce533d321be6a4234c807156f1774638c305f",
        "right": "lex-4f80cab395050ce30d785422978d249a8d8791b82526acad9fa02528ff69a72c",
    }
    for side, flag_id in flag_ids.items():
        queue = json.loads((output / "review" / side / "queue.json").read_bytes())
        assert [row["entry_id"] for row in queue["recognition"]] == [flag_id]
