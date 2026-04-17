from __future__ import annotations

import sys
from typing import Any

from ..core.models import VideoRecord, VideoStatus


def _is_tty() -> bool:
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


class ProgressUI:
    """Rich-powered progress display; falls back to plain lines when not a TTY."""

    def __init__(self, total: int, verbose: bool = False) -> None:
        self._total = total
        self._verbose = verbose
        self._current: VideoRecord | None = None
        self._tty = _is_tty()
        self._task_id: Any = None
        self._progress: Any = None

        if self._tty:
            self._init_rich()

    def _init_rich(self) -> None:
        try:
            from rich.progress import (
                BarColumn,
                DownloadColumn,
                Progress,
                SpinnerColumn,
                TextColumn,
                TimeRemainingColumn,
                TransferSpeedColumn,
            )
            self._progress = Progress(
                SpinnerColumn(),
                TextColumn("[bold blue]{task.description}"),
                BarColumn(),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
                transient=False,
            )
            self._task_id = self._progress.add_task("Starting…", total=None)
        except ImportError:
            self._tty = False

    def __enter__(self) -> "ProgressUI":
        if self._tty and self._progress:
            self._progress.__enter__()
        return self

    def __exit__(self, *args: object) -> None:
        if self._tty and self._progress:
            self._progress.__exit__(*args)

    def start_video(self, rec: VideoRecord) -> None:
        self._current = rec
        desc = f"[{rec.playlist_index or '?'}] {rec.title[:60]}" if rec.playlist_index else rec.title[:70]
        if self._tty and self._progress:
            self._progress.update(self._task_id, description=desc, completed=0, total=None)
        else:
            print(f"→ Downloading: {desc}", flush=True)

    def ytdlp_hook(self, d: dict[str, Any]) -> None:
        status = d.get("status")
        if status == "downloading" and self._tty and self._progress and self._task_id is not None:
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            self._progress.update(self._task_id, completed=downloaded, total=total)
        elif status == "finished":
            if self._tty and self._progress and self._task_id is not None:
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                self._progress.update(self._task_id, completed=total, total=total)

    def finish_video(self, status: VideoStatus) -> None:
        title = self._current.title[:60] if self._current else "?"
        symbol = {"done": "✓", "failed": "✗", "unavailable": "⊘"}.get(status.value, "?")
        if not self._tty:
            print(f"  {symbol} {title}", flush=True)

    def update_counters(self, done: int, failed: int, unavailable: int, skipped: int) -> None:
        if self._tty and self._progress:
            total_done = done + skipped + unavailable + failed
            self._progress.update(
                self._task_id,
                description=(
                    f"[green]{done} done[/] [red]{failed} failed[/] "
                    f"[yellow]{unavailable} unavail[/] [dim]{skipped} skipped[/] "
                    f"({total_done}/{self._total})"
                ),
            )
