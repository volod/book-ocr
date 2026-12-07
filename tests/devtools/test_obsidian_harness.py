"""The app harness can build its synthetic vaults without starting Obsidian."""

import json
import subprocess
import sys
from pathlib import Path


def test_harness_plant_builder_writes_its_session_manifest(tmp_path: Path) -> None:
    project_root = Path(__file__).resolve().parents[2]
    script = project_root / "scripts" / "obsidian-harness" / "planted_book.py"
    output = tmp_path / "plants"
    result = subprocess.run(
        [sys.executable, str(script), str(output)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stderr
    manifest = json.loads((output / "plants.json").read_text(encoding="utf-8"))
    assert {item["session"] for item in manifest["items"]} == set(manifest["sessions"])
    assert all(Path(path).is_dir() for path in manifest["sessions"].values())
