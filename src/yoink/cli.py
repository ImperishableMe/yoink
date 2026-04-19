from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated

import typer

from .core.models import FormatKind, FormatSpec, RateLimit

app = typer.Typer(
    name="yoink",
    help="Download YouTube videos, playlists, and channels with resumable state.",
    no_args_is_help=True,
)


# ── shared option factories ────────────────────────────────────────────────────

def _parse_sleep(val: str) -> tuple[float, float]:
    """Parse '5-15' or '10' into (min, max)."""
    m = re.match(r"^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)$", val.strip())
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        if lo > hi:
            raise typer.BadParameter("sleep min must be <= max")
        return lo, hi
    try:
        v = float(val)
        return v, v
    except ValueError:
        raise typer.BadParameter("Expected 'N' or 'MIN-MAX'")


def _build_fmt(
    audio: bool,
    audio_format: str,
    audio_quality: str,
    video_quality: str | None,
    no_metadata: bool,
    no_thumbnail: bool,
) -> FormatSpec:
    return FormatSpec(
        kind=FormatKind.AUDIO if audio else FormatKind.VIDEO,
        video_quality=video_quality,
        audio_format=audio_format,
        audio_quality=audio_quality,
        embed_metadata=not no_metadata,
        embed_thumbnail=not no_thumbnail,
    )


def _build_rate(sleep: str, retries: int, limit_rate: str | None) -> RateLimit:
    lo, hi = _parse_sleep(sleep)
    bps: int | None = None
    if limit_rate:
        bps = _parse_rate(limit_rate)
    return RateLimit(sleep_min=lo, sleep_max=hi, retries=retries, limit_rate_bps=bps)


def _parse_rate(val: str) -> int:
    """Parse e.g. '5M', '500K', '1G' into bytes/sec."""
    m = re.match(r"^(\d+(?:\.\d+)?)([KMG]?)$", val.strip().upper())
    if not m:
        raise typer.BadParameter("Expected e.g. '500K', '5M', '1G'")
    num = float(m.group(1))
    suffix = m.group(2)
    mult = {"K": 1024, "M": 1024**2, "G": 1024**3}.get(suffix, 1)
    return int(num * mult)


# ── download ──────────────────────────────────────────────────────────────────

@app.command()
def download(
    urls: Annotated[list[str], typer.Argument(help="One or more YouTube URLs")],
    outdir: Annotated[Path, typer.Option("--outdir", "-o", help="Output directory")] = Path("."),
    audio: Annotated[bool, typer.Option("--audio", help="Download audio only")] = False,
    audio_format: Annotated[str, typer.Option("--audio-format", help="mp3|m4a|opus")] = "m4a",
    audio_quality: Annotated[str, typer.Option("--audio-quality")] = "best",
    video_quality: Annotated[str | None, typer.Option("--quality", "-q", help="e.g. 1080p, 720p, best")] = None,
    no_metadata: Annotated[bool, typer.Option("--no-metadata")] = False,
    no_thumbnail: Annotated[bool, typer.Option("--no-thumbnail")] = False,
    sleep: Annotated[str, typer.Option("--sleep", help="'MIN-MAX' seconds between downloads")] = "5-15",
    retries: Annotated[int, typer.Option("--retries")] = 10,
    limit_rate: Annotated[str | None, typer.Option("--limit-rate", help="e.g. 5M, 500K")] = None,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    """Download videos, playlists, or channels."""
    from . import BUILD_DATE
    from .commands.download import run_download
    from .core.staleness import check_staleness

    warning = check_staleness(BUILD_DATE)
    if warning:
        try:
            from rich.console import Console
            Console().print(warning)
        except ImportError:
            print(warning)

    fmt = _build_fmt(audio, audio_format, audio_quality, video_quality, no_metadata, no_thumbnail)
    rate = _build_rate(sleep, retries, limit_rate)
    outdir.mkdir(parents=True, exist_ok=True)
    run_download(urls, outdir, fmt, rate, verbose=verbose)


# ── resume ────────────────────────────────────────────────────────────────────

@app.command()
def resume(
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("."),
    audio: Annotated[bool, typer.Option("--audio")] = False,
    audio_format: Annotated[str, typer.Option("--audio-format")] = "m4a",
    audio_quality: Annotated[str, typer.Option("--audio-quality")] = "best",
    video_quality: Annotated[str | None, typer.Option("--quality", "-q")] = None,
    no_metadata: Annotated[bool, typer.Option("--no-metadata")] = False,
    no_thumbnail: Annotated[bool, typer.Option("--no-thumbnail")] = False,
    sleep: Annotated[str, typer.Option("--sleep")] = "5-15",
    retries: Annotated[int, typer.Option("--retries")] = 10,
    limit_rate: Annotated[str | None, typer.Option("--limit-rate")] = None,
    retry_failed: Annotated[bool, typer.Option("--retry-failed", help="Also retry failed downloads")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    """Resume pending or interrupted downloads in OUTDIR."""
    from .commands.resume import run_resume
    fmt = _build_fmt(audio, audio_format, audio_quality, video_quality, no_metadata, no_thumbnail)
    rate = _build_rate(sleep, retries, limit_rate)
    run_resume(outdir, fmt, rate, retry_failed=retry_failed, verbose=verbose)


# ── list ──────────────────────────────────────────────────────────────────────

@app.command(name="list")
def list_cmd(
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("."),
    status: Annotated[
        str | None,
        typer.Option("--status", "-s", help="Filter: pending|done|failed|unavailable"),
    ] = None,
) -> None:
    """List tracked videos in OUTDIR."""
    from .commands.list_ import run_list
    run_list(outdir, status_filter=status)


# ── retry-failed ──────────────────────────────────────────────────────────────

@app.command(name="retry-failed")
def retry_failed_cmd(
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("."),
    audio: Annotated[bool, typer.Option("--audio")] = False,
    audio_format: Annotated[str, typer.Option("--audio-format")] = "m4a",
    audio_quality: Annotated[str, typer.Option("--audio-quality")] = "best",
    video_quality: Annotated[str | None, typer.Option("--quality", "-q")] = None,
    no_metadata: Annotated[bool, typer.Option("--no-metadata")] = False,
    no_thumbnail: Annotated[bool, typer.Option("--no-thumbnail")] = False,
    sleep: Annotated[str, typer.Option("--sleep")] = "5-15",
    retries: Annotated[int, typer.Option("--retries")] = 10,
    limit_rate: Annotated[str | None, typer.Option("--limit-rate")] = None,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    """Retry all failed (non-unavailable) downloads in OUTDIR."""
    from .commands.retry_failed import run_retry_failed
    fmt = _build_fmt(audio, audio_format, audio_quality, video_quality, no_metadata, no_thumbnail)
    rate = _build_rate(sleep, retries, limit_rate)
    run_retry_failed(outdir, fmt, rate, verbose=verbose)


# ── clean ─────────────────────────────────────────────────────────────────────

@app.command()
def clean(
    outdir: Annotated[Path, typer.Option("--outdir", "-o")] = Path("."),
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Skip confirmation")] = False,
) -> None:
    """Delete the .yt-dl state directory (keeps downloaded files)."""
    from .commands.clean import run_clean
    run_clean(outdir, yes=yes)
