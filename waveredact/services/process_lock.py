from __future__ import annotations

import os
import time
from pathlib import Path
from types import TracebackType
from typing import Self

if os.name == "nt":
    import msvcrt
else:
    import fcntl


class InterProcessQueueLock:
    """
    Cross-platform context manager to serialize access to GPU/VRAM between mutliple application instances started simultaneously
    """

    def __init__(self, lock_path: Path, poll_interval: float = 0.5):
        self.lock_path = lock_path
        self.poll_interval = poll_interval
        self._file = None

    def __enter__(self) -> Self:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self.lock_path, "w", encoding="utf-8")

        while True:
            try:
                self._try_lock()
                break
            except OSError:
                time.sleep(self.poll_interval)

        self._file.seek(0)
        self._file.write(str(os.getpid()))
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
