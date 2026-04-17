from __future__ import annotations

from datetime import datetime
from typing import Any

from .models import SourceRecord, VideoRecord


def build_source_record(
    url: str,
    records: list[VideoRecord],
    adapter: Any = None,
) -> SourceRecord:
    video_ids = [r.video_id for r in records if r.source_url == url]
    return SourceRecord(
        url=url,
        fetched_at=datetime.utcnow(),
        kind=_guess_kind(url, records),
        title=None,
        video_ids=video_ids,
        last_refreshed_at=datetime.utcnow(),
    )


def _guess_kind(url: str, records: list[VideoRecord]) -> str:
    matching = [r for r in records if r.source_url == url]
    if len(matching) == 1 and matching[0].playlist_id is None:
        return "video"
    if any(r.playlist_id for r in matching):
        return "playlist"
    return "multi"
