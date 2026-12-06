"""The installed contract catalog reports missing, changed, and unknown schema files."""

import json
from pathlib import Path

import pytest

from book_ocr.contracts import catalog


def test_schema_export_check_and_regeneration(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").touch()
    (tmp_path / "AGENTS.md").touch()
    args = ["--root", str(tmp_path)]
    root = tmp_path / "schemas"
    assert catalog.main(args) == 1
    assert catalog.main([*args, "--write"]) == 0
    assert len(catalog.schema_exports()) == 29
    shared = set()
    for exported in root.glob("*/*.schema.json"):
        schema_id = exported.parent.name
        namespace = "book-ocr" if schema_id.startswith("book-ocr.") else "llb"
        if namespace == "llb":
            shared.add(schema_id)
        current = json.loads(exported.read_bytes())
        version = exported.name.removesuffix(".schema.json")
        assert version == catalog.family(schema_id).version
        assert current["$id"] == f"urn:{namespace}:artifact-contract:{schema_id}:{version}"
        assert current["properties"]["schema_id"]["const"] == schema_id
    # Only the page-citation record keeps the shared namespace of the PDF text lane.
    assert shared == {"llb.pdf-citations"}
    schema = next(root.glob("*/*.schema.json"))
    schema.write_text("{}")
    orphan = root / "orphan.schema.json"
    orphan.touch()
    findings = catalog.export_problems(root)
    assert len(findings) == 2
    assert "drift" in findings[0] and str(schema) in findings[0]
    assert "unregistered" in findings[1] and str(orphan) in findings[1]
    assert catalog.main([*args, "--write"]) == 1
    orphan.unlink()
    assert catalog.main(args) == 0


@pytest.mark.parametrize(
    ("record", "message"),
    [
        ({"schema_id": "missing", "schema_version": "1.0.0"}, "unknown schema_id"),
        (
            {"schema_id": "llb.book-ocr-stage-record", "schema_version": "1.0.0"},
            "unknown schema_id",
        ),
        ({"schema_id": "book-ocr.stage-record", "schema_version": "0.0.0"}, "current is"),
        ({"schema_id": "book-ocr.stage-record"}, "no schema_id and schema_version"),
    ],
)
def test_contract_reader_refuses_unknown_ids_and_versions(record, message) -> None:
    with pytest.raises(catalog.ContractError, match=message):
        catalog.read_current(record)
