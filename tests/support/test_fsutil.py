"""Exact bytes: a file never takes a platform's line endings, and a bad text file is named."""

import os
import threading
from pathlib import Path

import pytest

from book_ocr.support.fsutil import (
    atomic_write_text,
    directory_lock,
    text_problem,
    unix_lines,
    write_record,
)
from tests.helpers.line_endings import crlf_text_files


def test_a_write_keeps_the_texts_own_bytes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    crlf_text_files(monkeypatch)
    (tmp_path / "platform.txt").write_text("one\ntwo\n", encoding="utf-8")
    assert (tmp_path / "platform.txt").read_bytes() == b"one\r\ntwo\r\n"
    atomic_write_text(tmp_path / "exact.txt", "one\n\u0442\u0432\u0430\n")
    assert (tmp_path / "exact.txt").read_bytes() == "one\n\u0442\u0432\u0430\n".encode()


def test_an_unchanged_record_is_not_rewritten_and_other_line_endings_are(tmp_path: Path) -> None:
    path = write_record("a\nb\n", tmp_path / "record.json")
    os.utime(path, ns=(1, 1))
    write_record("a\nb\n", path)
    assert path.stat().st_mtime_ns == 1
    # Text-mode reading calls these two equal; the bytes are not.
    path.write_bytes(b"a\r\nb\r\n")
    write_record("a\nb\n", path)
    assert path.read_bytes() == b"a\nb\n"


def test_every_line_ending_becomes_a_line_feed() -> None:
    assert unix_lines("a\r\nb\rc\nd\r\r\n") == "a\nb\nc\nd\n\n"


@pytest.mark.parametrize(
    ("data", "problem"),
    [
        (b"text\n", ""),
        ("\U0001d6cc\n".encode(), ""),
        (b"\xef\xbb\xbftext\n", "byte order mark"),
        (b"a\r\nb\n", "carriage return"),
        (b"text", "end with a line feed"),
        (b"", "end with a line feed"),
        (b"\xff\n", "not UTF-8"),
    ],
)
def test_an_inexact_text_file_is_named(data: bytes, problem: str) -> None:
    found = text_problem(data)
    assert problem in found and bool(found) == bool(problem)


def test_a_directory_lock_makes_the_next_writer_wait(tmp_path: Path) -> None:
    order: list[str] = []
    waiting = threading.Event()

    def second() -> None:
        waiting.set()
        with directory_lock(tmp_path):
            order.append("second")

    writer = threading.Thread(target=second)
    with directory_lock(tmp_path):
        writer.start()
        assert waiting.wait(5)
        writer.join(0.05)
        order.append("first")
    writer.join(5)
    assert order == ["first", "second"]
