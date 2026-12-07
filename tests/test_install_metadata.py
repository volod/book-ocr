"""The runtime metadata carries the same ontology Git pin as the project lock."""

import json
import tomllib
from importlib.metadata import distribution, requires
from urllib.parse import parse_qs, urlsplit

from tests.paths import PROJECT_ROOT


def test_the_installed_package_exposes_the_locked_ontology_git_requirement() -> None:
    lock = tomllib.loads((PROJECT_ROOT / "uv.lock").read_text(encoding="utf-8"))
    (locked,) = [package for package in lock["package"] if package["name"] == "kn-ontology"]
    source = urlsplit(locked["source"]["git"])
    (reference,) = parse_qs(source.query)["rev"]
    git_url = source._replace(query="", fragment="").geturl()
    runtime_requirement = f"kn-ontology @ git+{git_url}@{reference}"
    assert runtime_requirement in (requires("book-ocr") or [])

    installed = distribution("kn-ontology")
    origin = json.loads(installed.read_text("direct_url.json") or "{}")
    if origin.get("dir_info", {}).get("editable"):
        return
    assert installed.version == locked["version"]
    assert origin["url"] == git_url
    assert origin["vcs_info"]["commit_id"] == source.fragment
