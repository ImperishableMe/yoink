from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any

from ..ytdlp_adapter import YtdlpAdapter
from .models import FormatKind, VideoRecord, VideoStatus


@dataclass
class ResolvedVideo:
    video_id: str
    title: str
    url: str
    source_url: str
    playlist_id: str | None = None
    playlist_index: int | None = None


def resolve_urls(
    urls: list[str],
    format_kind: FormatKind,
    adapter: YtdlpAdapter | None = None,
    sleep_req_min: float = 1.0,
    sleep_req_max: float = 3.0,
    cached_info: dict[str, Any] | None = None,
) -> list[VideoRecord]:
    """Expand one or more URLs into a flat list of VideoRecord objects."""
    adp = adapter or YtdlpAdapter()
    records: list[VideoRecord] = []

    for i, url in enumerate(urls):
        if i > 0:
            time.sleep(random.uniform(sleep_req_min, sleep_req_max))

        info = cached_info.get(url) if cached_info else None
        if info is None:
            info = adp.extract_info(url, download=False)

        _expand_info(info, url, format_kind, records)

    return records


def _expand_info(info: dict[str, Any], source_url: str, format_kind: FormatKind, out: list[VideoRecord]) -> None:
    kind = info.get("_type", "video")

    if kind in ("playlist", "channel"):
        entries = info.get("entries") or []
        playlist_id = info.get("id") or info.get("title")
        for idx, entry in enumerate(entries, start=1):
            if entry is None:
                continue
            _append_video(entry, source_url, format_kind, out, playlist_id=playlist_id, playlist_index=idx)

    elif kind == "multi_video":
        for entry in info.get("entries") or []:
            if entry is not None:
                _append_video(entry, source_url, format_kind, out)

    else:
        # Single video
        _append_video(info, source_url, format_kind, out)


def _append_video(
    info: dict[str, Any],
    source_url: str,
    format_kind: FormatKind,
    out: list[VideoRecord],
    playlist_id: str | None = None,
    playlist_index: int | None = None,
) -> None:
    video_id = info.get("id")
    title = info.get("title") or info.get("fulltitle") or video_id or "Unknown"
    url = info.get("webpage_url") or info.get("url") or source_url
    if not video_id:
        return
    out.append(
        VideoRecord(
            video_id=video_id,
            format_kind=format_kind,
            source_url=source_url,
            title=title,
            status=VideoStatus.PENDING,
            playlist_id=playlist_id,
            playlist_index=playlist_index,
        )
    )
