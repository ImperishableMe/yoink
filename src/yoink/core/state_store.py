from __future__ import annotations

import json
import os
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from .lock import DirectoryLock
from .models import FormatKind, SourceRecord, VideoRecord, VideoStatus

_DT_FMT = "%Y-%m-%dT%H:%M:%S"


def _dt_dumps(dt: datetime | None) -> str | None:
    return dt.strftime(_DT_FMT) if dt is not None else None


def _dt_loads(s: str | None) -> datetime | None:
    return datetime.strptime(s, _DT_FMT) if s is not None else None


def _video_to_dict(r: VideoRecord) -> dict[str, Any]:
    return {
        "video_id": r.video_id,
        "format_kind": r.format_kind.value,
        "source_url": r.source_url,
        "title": r.title,
        "status": r.status.value,
        "attempts": r.attempts,
        "last_error": r.last_error,
        "last_attempt_at": _dt_dumps(r.last_attempt_at),
        "output_path_rel": r.output_path_rel,
        "filesize": r.filesize,
        "playlist_id": r.playlist_id,
        "playlist_index": r.playlist_index,
    }


def _video_from_dict(d: dict[str, Any]) -> VideoRecord:
    return VideoRecord(
        video_id=d["video_id"],
        format_kind=FormatKind(d["format_kind"]),
        source_url=d["source_url"],
        title=d["title"],
        status=VideoStatus(d["status"]),
        attempts=d.get("attempts", 0),
        last_error=d.get("last_error"),
        last_attempt_at=_dt_loads(d.get("last_attempt_at")),
        output_path_rel=d.get("output_path_rel"),
        filesize=d.get("filesize"),
        playlist_id=d.get("playlist_id"),
        playlist_index=d.get("playlist_index"),
    )


def _source_to_dict(s: SourceRecord) -> dict[str, Any]:
    return {
        "url": s.url,
        "fetched_at": _dt_dumps(s.fetched_at),
        "kind": s.kind,
        "title": s.title,
        "video_ids": s.video_ids,
        "last_refreshed_at": _dt_dumps(s.last_refreshed_at),
    }


def _source_from_dict(d: dict[str, Any]) -> SourceRecord:
    return SourceRecord(
        url=d["url"],
        fetched_at=_dt_loads(d["fetched_at"]) or datetime.utcnow(),
        kind=d["kind"],
        title=d.get("title"),
        video_ids=d.get("video_ids", []),
        last_refreshed_at=_dt_loads(d.get("last_refreshed_at")),
    )


def _atomic_write(path: Path, data: str) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)


class StateStore:
    """Manages .yt-dl/ state directory for a given output directory."""

    STATE_DIR = ".yt-dl"

    def __init__(self, outdir: Path) -> None:
        self._outdir = outdir
        self._state_dir = outdir / self.STATE_DIR
        self._lock_path = self._state_dir / ".lock"
        self._state_path = self._state_dir / "state.json"
        self._sources_path = self._state_dir / "sources.json"
        self._playlist_cache_dir = self._state_dir / "playlist-cache"
        self._logs_dir = self._state_dir / "logs"
        self._lock: DirectoryLock | None = None

    def __enter__(self) -> StateStore:
        self._state_dir.mkdir(parents=True, exist_ok=True)
        self._playlist_cache_dir.mkdir(exist_ok=True)
        self._logs_dir.mkdir(exist_ok=True)
        self._lock = DirectoryLock(self._lock_path)
        self._lock.__enter__()
        return self

    def __exit__(self, *args: object) -> None:
        if self._lock:
            self._lock.__exit__(*args)

    # ── sources ──────────────────────────────────────────────────────────────

    def load_sources(self) -> list[SourceRecord]:
        if not self._sources_path.exists():
            return []
        raw = json.loads(self._sources_path.read_text("utf-8"))
        return [_source_from_dict(d) for d in raw]

    def add_source(self, src: SourceRecord) -> None:
        sources = {s.url: s for s in self.load_sources()}
        sources[src.url] = src
        _atomic_write(self._sources_path, json.dumps([_source_to_dict(s) for s in sources.values()], indent=2))

    def remove_source(self, url: str) -> None:
        sources = [s for s in self.load_sources() if s.url != url]
        _atomic_write(self._sources_path, json.dumps([_source_to_dict(s) for s in sources], indent=2))

    # ── videos ───────────────────────────────────────────────────────────────

    def _load_state_raw(self) -> dict[str, dict[str, Any]]:
        if not self._state_path.exists():
            return {}
        return cast(dict[str, dict[str, Any]], json.loads(self._state_path.read_text("utf-8")))

    def _make_key(self, video_id: str, format_kind: FormatKind, source_url: str) -> str:
        return f"{video_id}|{format_kind.value}|{source_url}"

    def load_videos(self) -> list[VideoRecord]:
        raw = self._load_state_raw()
        return [_video_from_dict(d) for d in raw.values()]

    def upsert_video(self, rec: VideoRecord) -> None:
        raw = self._load_state_raw()
        key = self._make_key(rec.video_id, rec.format_kind, rec.source_url)
        raw[key] = _video_to_dict(rec)
        _atomic_write(self._state_path, json.dumps(raw, indent=2))

    def get_video(self, video_id: str, format_kind: FormatKind, source_url: str) -> VideoRecord | None:
        raw = self._load_state_raw()
        key = self._make_key(video_id, format_kind, source_url)
        d = raw.get(key)
        return _video_from_dict(d) if d else None

    # ── reconciliation ───────────────────────────────────────────────────────

    def reconcile_with_filesystem(self) -> int:
        """Flip DONE→PENDING for any record whose output file is missing. Returns count."""
        raw = self._load_state_raw()
        flipped = 0
        for key, d in raw.items():
            if d.get("status") == VideoStatus.DONE.value:
                rel = d.get("output_path_rel")
                if rel and not (self._outdir / rel).exists():
                    d["status"] = VideoStatus.PENDING.value
                    d["last_error"] = "File missing on disk; queued for re-download"
                    flipped += 1
        if flipped:
            _atomic_write(self._state_path, json.dumps(raw, indent=2))
        return flipped

    # ── playlist cache ────────────────────────────────────────────────────────

    def cache_playlist(self, url: str, data: dict[str, Any]) -> None:
        safe = url.replace("/", "_").replace(":", "_")[:80]
        path = self._playlist_cache_dir / f"{safe}.json"
        entry = {"url": url, "cached_at": _dt_dumps(datetime.utcnow()), "data": data}
        _atomic_write(path, json.dumps(entry, indent=2))

    def load_cached_playlist(
        self, url: str, max_age_hours: float = 24.0
    ) -> dict[str, Any] | None:
        safe = url.replace("/", "_").replace(":", "_")[:80]
        path = self._playlist_cache_dir / f"{safe}.json"
        if not path.exists():
            return None
        entry = json.loads(path.read_text("utf-8"))
        cached_at = _dt_loads(entry.get("cached_at"))
        if cached_at is None:
            return None
        age_hours = (datetime.utcnow() - cached_at).total_seconds() / 3600
        if age_hours > max_age_hours:
            return None
        data = entry.get("data")
        return cast(dict[str, Any], data) if data is not None else None

    # ── logs ─────────────────────────────────────────────────────────────────

    def new_run_log_path(self) -> Path:
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        return self._logs_dir / f"run-{ts}.log"

    # ── wipe ─────────────────────────────────────────────────────────────────

    def wipe(self) -> None:
        """Delete only .yt-dl/ directory, never user content."""
        import shutil
        if self._state_dir.exists():
            shutil.rmtree(self._state_dir)

    # ── iteration helpers ─────────────────────────────────────────────────────

    def iter_pending(self, format_kind: FormatKind | None = None) -> Iterator[VideoRecord]:
        for rec in self.load_videos():
            if rec.status == VideoStatus.PENDING:
                if format_kind is None or rec.format_kind == format_kind:
                    yield rec

    def iter_failed(self, format_kind: FormatKind | None = None) -> Iterator[VideoRecord]:
        for rec in self.load_videos():
            if rec.status == VideoStatus.FAILED:
                if format_kind is None or rec.format_kind == format_kind:
                    yield rec
