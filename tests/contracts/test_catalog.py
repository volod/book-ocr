"""The installed contract catalog reports missing, changed, and unknown schema files."""

import json
from pathlib import Path

import pytest
from kn_ontology.contracts import catalog as ontology_catalog

from book_ocr.contracts import catalog


def test_schema_export_check_and_regeneration(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").touch()
    (tmp_path / "AGENTS.md").touch()
    args = ["--root", str(tmp_path)]
    root = tmp_path / "schemas"
    assert catalog.main(args) == 1
    assert catalog.main([*args, "--write"]) == 0
    assert len(catalog.schema_exports()) == 37
    shared = set()
    ontology_ids = set()
    for exported in root.glob("*/*.schema.json"):
        schema_id = exported.parent.name
        namespace = schema_id.split(".", 1)[0]
        if namespace == "llb":
            shared.add(schema_id)
        if namespace == "kn-ontology":
            ontology_ids.add(schema_id)
        current = json.loads(exported.read_bytes())
        version = exported.name.removesuffix(".schema.json")
        assert version == catalog.family(schema_id).version
        assert current["$id"] == f"urn:{namespace}:artifact-contract:{schema_id}:{version}"
        assert current["properties"]["schema_id"]["const"] == schema_id
    # Only the page-citation record keeps the shared namespace of the PDF text lane.
    assert shared == {"llb.pdf-citations"}
    assert ontology_ids == {family.schema_id for family in ontology_catalog.FAMILIES}
    assert len(ontology_ids) == 5
    assert ontology_catalog.schema_exports() == {
        path: data
        for path, data in catalog.schema_exports().items()
        if path.split("/", 1)[0] in ontology_ids
    }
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


def test_an_earlier_published_schema_may_stay_but_never_change(tmp_path: Path) -> None:
    """A 2.0.0 package lists its member schemas' digests, so their files stay as published."""
    committed = Path(__file__).resolve().parents[2] / "schemas"
    root = tmp_path / "schemas"
    catalog.write_exports(root)
    earlier = [
        Path(schema_id) / f"{version}.schema.json"
        for schema_id, versions in catalog.PREVIOUS_VERSIONS.items()
        for version in versions
    ]
    assert earlier
    for relative in earlier:
        (root / relative).write_bytes((committed / relative).read_bytes())
    assert catalog.export_problems(root) == []
    changed = root / earlier[0]
    changed.write_bytes(changed.read_bytes() + b"\n")
    (finding,) = catalog.export_problems(root)
    assert "earlier version changed" in finding and str(changed) in finding
