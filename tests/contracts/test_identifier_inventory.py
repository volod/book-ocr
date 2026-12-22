"""Gate G1: every identifier site is declared, and no document identity is hashed elsewhere."""

from pathlib import Path

import pytest

import book_ocr
from book_ocr.devtools.identifier_inventory import inventory_problems

_PACKAGE = Path(book_ocr.__file__).parent
_INVENTORY = Path(__file__).with_name("identifier_inventory.tsv")


def test_every_identifier_site_is_declared() -> None:
    assert inventory_problems(_PACKAGE, _INVENTORY) == []


@pytest.mark.parametrize(
    "code",
    [
        "import hashlib\nkey = 'book-' + hashlib.sha256(text).hexdigest()[:32]",
        "from hashlib import sha256 as make\nkey = make(text)",
        "import uuid\nkey = uuid.uuid5(scope, name)",
        "from book_ocr.contracts.keys import part_identity\nkey = part_identity(a, b, c, 0)",
        "def document_id(text): return text",
        "path = f'{prefix}-{suffix}.md'",
    ],
)
def test_an_undeclared_producer_is_refused(tmp_path: Path, code: str) -> None:
    package = tmp_path / "package"
    package.mkdir()
    (package / "rogue.py").write_text(code, encoding="utf-8")
    empty = tmp_path / "inventory.tsv"
    empty.write_text(_INVENTORY.read_text(encoding="ascii").splitlines()[0] + "\n", "ascii")
    problems = inventory_problems(package, empty)
    assert problems and all(problem.startswith("rogue") for problem in problems)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("\tintegrity digest\tkeep", "\tcontent key\tregistered", "outside the key module"),
        ("\tintegrity digest\tkeep", "\tdocument name\tkeep", "outside the key module"),
        ("\tcontent key\tregistered", "\tcontent key\tkeep", "cannot be 'keep'"),
        ("\t1\tcontent key", "\t2\tcontent key", "declared 2, found 1"),
    ],
)
def test_a_misdeclared_site_is_refused(tmp_path: Path, old: str, new: str, message: str) -> None:
    planted = tmp_path / "inventory.tsv"
    planted.write_text(_INVENTORY.read_text("ascii").replace(old, new), encoding="ascii")
    assert any(message in problem for problem in inventory_problems(_PACKAGE, planted))
