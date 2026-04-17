from __future__ import annotations

import fcntl
import os
from pathlib import Path


class AlreadyLocked(Exception):
    def __init__(self, pid: int) -> None:
        self.pid = pid
        super().__init__(f"Output directory is already locked by PID {pid}")


class DirectoryLock:
    """Advisory flock on .yt-dl/.lock; POSIX only."""

    def __init__(self, lock_path: Path) -> None:
        self._path = lock_path
        self._fd: int | None = None

    def __enter__(self) -> "DirectoryLock":
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._fd = os.open(str(self._path), os.O_WRONLY | os.O_CREAT, 0o600)
        try:
            fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            # Try to read holder PID
            try:
                pid = int(self._path.read_text().strip())
            except Exception:
                pid = -1
            os.close(self._fd)
            self._fd = None
            raise AlreadyLocked(pid)
        # Write our PID
        os.ftruncate(self._fd, 0)
        os.write(self._fd, str(os.getpid()).encode())
        return self

    def __exit__(self, *_: object) -> None:
        if self._fd is not None:
            fcntl.flock(self._fd, fcntl.LOCK_UN)
            os.close(self._fd)
            self._fd = None
