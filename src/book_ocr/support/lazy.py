"""Package exports resolved on first use.

A package that re-exports its entry points eagerly imports its heaviest module whenever any of
its submodules is imported. The projection, the reading vault, and the knowledge domain depend on
each other's small helpers, so eager exports closed an import cycle: importing
`book_ocr.recovery.publication.projection.build` first failed. A lazy export keeps
`from book_ocr.recovery.publication.vault import build_vault` working and loads the module only
when that name is read.
"""

from collections.abc import Callable, Mapping
from importlib import import_module
from typing import Any


def lazy_exports(package: str, exports: Mapping[str, str]) -> Callable[[str], Any]:
    """A module ``__getattr__`` that imports ``exports[name]`` and returns its ``name``."""

    def __getattr__(name: str) -> Any:
        module = exports.get(name)
        if module is None:
            raise AttributeError(f"module {package!r} has no attribute {name!r}")
        return getattr(import_module(module), name)

    return __getattr__
