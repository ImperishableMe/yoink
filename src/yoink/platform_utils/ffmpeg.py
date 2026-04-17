from __future__ import annotations

import sys
from pathlib import Path


def bundled_ffmpeg_path() -> Path | None:
    """Return path to bundled ffmpeg when running under PyInstaller --onefile; else None."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidate = Path(sys._MEIPASS) / "ffmpeg" / "ffmpeg"
        if candidate.exists():
            return candidate
    return None
