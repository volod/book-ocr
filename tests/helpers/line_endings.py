"""Run code under the text-file conventions of a platform that ends lines with CRLF."""

import builtins
import inspect
import io
import tempfile
from collections.abc import Callable
from typing import Any

import pytest

_TEXT_WRITES = frozenset("wax+")


def crlf_text_files(patch: pytest.MonkeyPatch) -> None:
    """Make every text-mode write that names no line ending translate `\\n` to `\\r\\n`.

    That is what `open`, `Path.write_text`, and a text temporary file do on Windows.
    """
    for module in (io, builtins):
        patch.setattr(module, "open", _translating(module.open))
    patch.setattr(tempfile, "NamedTemporaryFile", _translating(tempfile.NamedTemporaryFile))


def _translating(function: Callable[..., Any]) -> Callable[..., Any]:
    """``function`` with CRLF as its default line ending for text writes."""
    signature = inspect.signature(function)

    def call(*args: Any, **kwargs: Any) -> Any:
        given = signature.bind(*args, **kwargs)
        given.apply_defaults()
        mode = given.arguments["mode"]
        if "b" not in mode and _TEXT_WRITES & set(mode) and given.arguments["newline"] is None:
            given.arguments["newline"] = "\r\n"
            return function(*given.args, **given.kwargs)
        return function(*args, **kwargs)

    return call
