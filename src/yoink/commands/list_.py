from __future__ import annotations

from pathlib import Path

from ..core.models import VideoStatus
from ..core.state_store import StateStore


def run_list(outdir: Path, status_filter: str | None = None) -> None:
    with StateStore(outdir) as store:
        videos = store.load_videos()

    if not videos:
        print("No videos tracked in this directory.")
        return

    try:
        from rich.console import Console
        from rich.table import Table

        console = Console()
        table = Table(title=f"Videos in {outdir}", show_header=True, header_style="bold")
        table.add_column("Status", style="bold", width=12)
        table.add_column("ID", width=12)
        table.add_column("Title")
        table.add_column("Attempts", justify="right", width=8)

        status_colors = {
            VideoStatus.DONE: "green",
            VideoStatus.PENDING: "blue",
            VideoStatus.DOWNLOADING: "yellow",
            VideoStatus.FAILED: "red",
            VideoStatus.UNAVAILABLE: "dim",
        }

        for v in videos:
            if status_filter and v.status.value != status_filter:
                continue
            color = status_colors.get(v.status, "")
            table.add_row(
                f"[{color}]{v.status.value}[/{color}]" if color else v.status.value,
                v.video_id,
                v.title[:60],
                str(v.attempts),
            )

        console.print(table)
    except ImportError:
        for v in videos:
            if status_filter and v.status.value != status_filter:
                continue
            print(f"{v.status.value:12} {v.video_id} {v.title[:50]}")
