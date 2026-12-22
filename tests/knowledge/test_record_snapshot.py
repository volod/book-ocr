"""Every knowledge record of both planted books keeps its exact content.

The digests cover each record's sorted JSON. Re-pin them only for an intended change, after a
field-by-field comparison with the previous capture shows nothing else moved.
"""

import hashlib
import json
from pathlib import Path

from tests.helpers.ontology_capture import capture, prepare
from tests.paths import PROJECT_ROOT

_SNAPSHOT = PROJECT_ROOT / "tests/fixtures/ontology/record-digests.json"


def record_digest(record: dict[str, object]) -> str:
    data = json.dumps(record, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def test_published_records_equal_the_pinned_capture(tmp_path: Path) -> None:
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
        "left": "lex-00842c9997458a18bea9f109ec9502d8",
        "right": "lex-008a1807615381068883fefd9ba9ddd4",
    }
    for side, flag_id in flag_ids.items():
        queue = json.loads((output / "review" / side / "queue.json").read_bytes())
        assert [row["entry_id"] for row in queue["recognition"]] == [flag_id]
