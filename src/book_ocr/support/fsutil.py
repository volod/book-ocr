"""Small filesystem helpers shared across recovery stages.

`atomic_write_text` is the single way a stage rewrites a whole file: write a sibling temp file,
then `Path.replace` it into place, so a crash mid-write never leaves a half-written record. It
writes the text's exact UTF-8 bytes, so a file never takes the platform's line endings.
"""

import fcntl
import hashlib
import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SHA256_READ_CHUNK_BYTES = 1024 * 1024
_UTF8_BOM = b"\xef\xbb\xbf"


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically replace ``path`` with UTF-8 text using a sibling temporary file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp:
            temp.write(content.encode("utf-8"))
            temp_path = Path(temp.name)
        temp_path.replace(path)
    except BaseException:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        raise


def write_record(text: str, path: Path) -> Path:
    """Write ``text`` atomically; an unchanged file is left untouched, mtime included."""
    if path.is_file() and path.read_bytes() == text.encode("utf-8"):
        return path
    atomic_write_text(path, text)
    return path


def unix_lines(text: str) -> str:
    """``text`` with every CRLF and lone CR as a line feed."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def text_problem(data: bytes) -> str:
    """Why ``data`` is not an exact text file, or an empty string.

    An exact text file is UTF-8 without a byte order mark, has line-feed line endings, and ends
    with a line feed.
    """
    if data.startswith(_UTF8_BOM):
        return "starts with a byte order mark"
    if b"\r" in data:
        return "has a carriage return; line endings are line feeds"
    if not data.endswith(b"\n"):
        return "does not end with a line feed"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "is not UTF-8"
    return ""


@contextmanager
def directory_lock(path: Path) -> Iterator[None]:
    """Hold the exclusive lock of an existing directory; other writers of it wait."""
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        yield
    finally:
        os.close(directory)


def sha256_file(path: Path) -> str:
    """Hex SHA-256 of a file, read in bounded chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(SHA256_READ_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()
