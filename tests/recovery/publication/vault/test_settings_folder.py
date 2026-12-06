"""Re-rendering keeps the operator's Obsidian settings folder and nothing else foreign.

The implementation audit found that publication swapped in a fresh tree, so a re-render after
review decisions deleted `.obsidian/` -- the app settings and installed plugins the operator set
up for the Obsidian acceptance. Generated files still reproduce byte for byte, and any other file
absent from the new tree is still dropped.
"""

from pathlib import Path

from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.testing.project_sample import sample_run

_SETTINGS = ".obsidian"


def _generated(vault: Path) -> dict[str, bytes]:
    return {
        path.relative_to(vault).as_posix(): path.read_bytes()
        for path in sorted(vault.rglob("*"))
        if path.is_file() and _SETTINGS not in path.relative_to(vault).parts
    }


def test_rerender_keeps_obsidian_settings_and_drops_other_foreign_files(tmp_path: Path) -> None:
    run = sample_run(tmp_path)
    options = RenderOptions(output=tmp_path / "vault")
    vault = build_vault(run, options)
    first = _generated(vault)
    plugin = vault / _SETTINGS / "plugins" / "tag-ontology"
    plugin.mkdir(parents=True)
    (vault / _SETTINGS / "app.json").write_text('{"useMarkdownLinks": true}\n', "utf-8")
    (plugin / "data.json").write_text("{}\n", encoding="utf-8")
    stray = vault / "scratch.md"
    stray.write_text("operator note\n", encoding="utf-8")
    build_vault(run, options)
    assert (vault / _SETTINGS / "app.json").read_text("utf-8") == '{"useMarkdownLinks": true}\n'
    assert (plugin / "data.json").is_file()
    assert not stray.exists()
    assert _generated(vault) == first
    assert validate_book(vault).ok
