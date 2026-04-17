from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class VideoStatus(str, Enum):
    PENDING = "pending"
    DOWNLOADING = "downloading"
    DONE = "done"
    FAILED = "failed"
    UNAVAILABLE = "unavailable"


class FormatKind(str, Enum):
    AUDIO = "audio"
    VIDEO = "video"


@dataclass
class FormatSpec:
    kind: FormatKind
    video_quality: str | None = None  # "480p"|"720p"|"1080p"|"2160p"|"best"
    video_container: str = "mp4"
    audio_format: str = "m4a"         # mp3|m4a|opus
    audio_quality: str = "best"
    embed_metadata: bool = True
    embed_thumbnail: bool = True


@dataclass
class RateLimit:
    sleep_min: float = 5.0
    sleep_max: float = 15.0
    sleep_req_min: float = 1.0
    sleep_req_max: float = 3.0
    retries: int = 10
    limit_rate_bps: int | None = None


@dataclass
class SourceRecord:
    url: str
    fetched_at: datetime
    kind: str                          # video|playlist|channel|multi
    title: str | None
    video_ids: list[str] = field(default_factory=list)
    last_refreshed_at: datetime | None = None


@dataclass
class VideoRecord:
    video_id: str
    format_kind: FormatKind
    source_url: str                    # part of composite key
    title: str
    status: VideoStatus = VideoStatus.PENDING
    attempts: int = 0
    last_error: str | None = None
    last_attempt_at: datetime | None = None
    output_path_rel: str | None = None  # relative to OUTDIR
    filesize: int | None = None
    playlist_id: str | None = None
    playlist_index: int | None = None

    @property
    def key(self) -> tuple[str, FormatKind, str]:
        return (self.video_id, self.format_kind, self.source_url)


@dataclass
class RunConfig:
    out_dir: str
    urls: list[str]
    format_spec: FormatSpec
    rate_limit: RateLimit
    refresh_cache: bool = False
    dry_run: bool = False


@dataclass
class RunResult:
    done: int = 0
    failed: int = 0
    unavailable: int = 0
    skipped: int = 0
    elapsed_seconds: float = 0.0
