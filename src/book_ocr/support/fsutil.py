"""Small filesystem helpers shared across recovery stages.

`atomic_write_text` is the single way a stage rewrites a whole file: write a sibling temp file,
then `Path.replace` it into place, so a crash mid-write never leaves a half-written record.
"""

import hashlib
import tempfile
from pathlib import Path

SHA256_READ_CHUNK_BYTES = 1024 * 1024


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically replace ``path`` with UTF-8 text using a sibling temporary file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp:
            temp.write(content)
            temp_path = Path(temp.name)
        temp_path.replace(path)
    except BaseException:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        raise


def write_record(text: str, path: Path) -> Path:
    """Write ``text`` atomically; an unchanged file is left untouched, mtime included."""
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, text)
    return path


def sha256_file(path: Path) -> str:
    """Hex SHA-256 of a file, read in bounded chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(SHA256_READ_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()
