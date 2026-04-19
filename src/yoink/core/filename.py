from __future__ import annotations

from pathlib import Path

from .models import FormatKind, FormatSpec


def build_outtmpl(outdir: Path, fmt: FormatSpec, playlist_title: str | None) -> str:
    """Return the yt-dlp outtmpl string for a given context."""
    ext = _ext(fmt)
    if playlist_title:
        # <OUTDIR>/<playlist_title>/NN - <title>.<ext>
        safe = _safe(playlist_title)
        return str(outdir / safe / "%(playlist_index)02d - %(title)s.%(ext)s")
    # Standalone video
    return str(outdir / f"%(title)s.{ext}")


def _ext(fmt: FormatSpec) -> str:
    if fmt.kind == FormatKind.AUDIO:
        return fmt.audio_format
    return fmt.video_container


def _safe(name: str) -> str:
    """Replace filesystem-unsafe characters."""
    for ch in r'\/:*?"<>|':
        name = name.replace(ch, "_")
    return name.strip()
