from __future__ import annotations

import errno
import os
import time
from collections.abc import Callable
from pathlib import Path
from types import TracebackType
from typing import Self

if os.name == "nt":
    import msvcrt
else:
    import fcntl

_LOCK_CONTENTION_ERRNOS = frozenset({
    errno.EACCES,
    errno.EAGAIN,
    errno.EWOULDBLOCK,
    errno.EDEADLK,
})


class InterProcessQueueLock:
    """
    Cross-platform context manager to serialize access to GPU/VRAM between mutliple application instances started simultaneously

    Attributes:
        lock_path (Path) : path of the process lock file
        pool_interval (float) : default value 0.5 . Waiting time between each lock try
        on_wait (Callable[[], None] | None) : callback to show the user the queue message
    """

    def __init__(self, lock_path: Path, on_wait: Callable[[], None] | None = None, poll_interval: float = 0.5):
        self.lock_path = lock_path
        self.poll_interval = poll_interval
        self.on_wait = on_wait
        self._file = None

    def __enter__(self) -> Self:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self.lock_path, "a+b")

        try:
            self._try_lock()
        except OSError as exc:
            if exc.errno not in _LOCK_CONTENTION_ERRNOS:
                self._close_file()
                raise
                
            if self.on_wait:
                self.on_wait()

            while True:
                time.sleep(self.poll_interval)
                try:
                    self._try_lock()
                    break
                except OSError as retry_exc:
                    if retry_exc.errno not in _LOCK_CONTENTION_ERRNOS:
                        self._close_file()
                        raise

        self._file.seek(0)
        self._file.truncate()
        self._file.write(b"L" + str(os.getpid()).encode("ascii"))
        self._file.flush()
        return self

    def __exit__(
            self, 
            exc_type: type[BaseException] | None, 
            exc_val: BaseException | None, 
            exc_tb: TracebackType | None
    ) -> None:
        if self._file:
            try:
                self._unlock()
            finally:
                self._close_file()

    def _close_file(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def _try_lock(self) -> None:
        assert self._file is not None
        if os.name == "nt":
            self._file.seek(0)
            msvcrt.locking(self._file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(self._file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(self) -> None:
        assert self._file is not None
        if os.name == "nt":
            self._file.seek(0)
            msvcrt.locking(self._file.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
