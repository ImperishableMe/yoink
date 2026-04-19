from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .models import FormatKind, FormatSpec, RateLimit


def build_ytdl_opts(
    fmt: FormatSpec,
    rate: RateLimit,
    outtmpl: str,
    ffmpeg_location: str | None,
    progress_hooks: list[Callable[[dict[str, Any]], None]] | None = None,
    logger: Any = None,
) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "outtmpl": outtmpl,
        "retries": rate.retries,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,  # we drive progress via hooks
    }

    if ffmpeg_location:
        opts["ffmpeg_location"] = ffmpeg_location

    if rate.limit_rate_bps:
        opts["ratelimit"] = rate.limit_rate_bps

    if logger:
        opts["logger"] = logger

    if progress_hooks:
        opts["progress_hooks"] = list(progress_hooks)

    if fmt.kind == FormatKind.VIDEO:
        quality = fmt.video_quality or "best"
        if quality == "best":
            fmt_str = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
        else:
            # e.g. "1080p" → height=1080
            height = quality.rstrip("p")
            fmt_str = (
                f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]"
                f"/bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
            )
        opts["format"] = fmt_str
        opts["merge_output_format"] = fmt.video_container

        post: list[dict[str, Any]] = []
        if fmt.embed_metadata:
            post.append({"key": "FFmpegMetadata", "add_metadata": True})
        if fmt.embed_thumbnail:
            post.append({"key": "EmbedThumbnail"})
            opts["writethumbnail"] = True
        if post:
            opts["postprocessors"] = post

    else:  # AUDIO
        audio_fmt = fmt.audio_format  # mp3|m4a|opus
        opts["format"] = "bestaudio/best"
        post = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_fmt,
                "preferredquality": fmt.audio_quality,
            }
        ]
        if fmt.embed_metadata:
            post.append({"key": "FFmpegMetadata", "add_metadata": True})
        if fmt.embed_thumbnail:
            post.append({"key": "EmbedThumbnail"})
            opts["writethumbnail"] = True
        opts["postprocessors"] = post

    return opts
