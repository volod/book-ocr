"""Poll a reader on a daemon thread for the length of a `with` block.

A survey smoke records what was true WHILE a command ran (peak VRAM, a model placement), not
after it. The reader is injected, a transient read error never ends the measurement, and a `None`
reader turns the sampler into a no-op so a host without the signal needs no branch.
"""

import contextlib
import threading
from collections.abc import Callable
from types import TracebackType
from typing import Self, TypeVar

_T = TypeVar("_T")
_JOIN_TIMEOUT_S = 2


class BackgroundSampler[T]:
    """Poll an injected reader on a daemon thread; subclasses decide what to keep."""

    def __init__(self, reader: Callable[[], T] | None, interval: float = 0.5) -> None:
        self.reader = reader
        self.interval = interval
        self._stop: threading.Event | None = None
        self._thread: threading.Thread | None = None

    def _record(self, value: T) -> None:
        """Keep what this sampler keeps from one reading."""
        raise NotImplementedError

    def sample(self) -> T | None:
        if self.reader is None:
            return None
        value = self.reader()
        self._record(value)
        return value

    def _loop(self) -> None:
        while self._stop is not None and not self._stop.is_set():
            with contextlib.suppress(Exception):  # a transient read must not end it
                self.sample()
            self._stop.wait(self.interval)

    def __enter__(self) -> Self:
        if self.reader is not None:
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._stop is not None:
            self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=_JOIN_TIMEOUT_S)
