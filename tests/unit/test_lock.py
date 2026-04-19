from pathlib import Path

import pytest

from yoink.core.lock import AlreadyLocked, DirectoryLock


def test_lock_creates_file(tmp_path: Path) -> None:
    lock_path = tmp_path / ".lock"
    with DirectoryLock(lock_path):
        assert lock_path.exists()


def test_second_lock_raises(tmp_path: Path) -> None:
    lock_path = tmp_path / ".lock"
    with DirectoryLock(lock_path):
        with pytest.raises(AlreadyLocked):
            DirectoryLock(lock_path).__enter__()


def test_lock_releases_on_exit(tmp_path: Path) -> None:
    lock_path = tmp_path / ".lock"
    with DirectoryLock(lock_path):
        pass
    # Should be acquirable again
    with DirectoryLock(lock_path):
        pass
